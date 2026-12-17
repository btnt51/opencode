"""Public MCP OAuth refresh success and temporary failure scenarios."""

import base64
import copy
import hashlib
import hmac
import http.server
import json
import os
import secrets
import socket
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_mcp_auth


CASES_SHA256 = "5b4518baf648b0ca5af7ad35aa7c3bb97e605fab96cef16dc19650072c767a15"


class RefreshProvider(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.request_lock = threading.Lock()
        self.tokens = {label: secrets.token_urlsafe(24) for label in ("A", "B", "R1", "R2")}
        self.accepted_access_token = None
        self.phase = "oauth"
        self.operation_tracking = False
        self.all_requests = []
        self.operation_requests = []
        self.optional_gets = []
        self.authorization = None
        self.connection_id = None
        self.current_session_id = None
        self.current_session_owner = None
        self.issued_session_ids = []
        self.issued_session_bearers = []
        self.mcp_observations = []
        self.oauth_checks = []
        self.oauth_metadata = 0
        self.invalid_grant_count = 0
        self.unavailable_count = 0
        super().__init__(("127.0.0.1", 0), RefreshHandler)

    @property
    def base_url(self):
        return "http://127.0.0.1:" + str(self.server_address[1])

    @property
    def mcp_url(self):
        return self.base_url + "/mcp"

    def token_label(self, value):
        for label, token in self.tokens.items():
            if isinstance(value, str) and hmac.compare_digest(value, token):
                return label
        return "absent" if not value else "unknown"


class RefreshHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def send_json(self, status, value, headers=None):
        payload = json.dumps(value, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()

    def send_empty(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_text(self, status, value):
        payload = value.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()

    def record(self, value, include_operation=True):
        with self.server.request_lock:
            self.server.all_requests.append(value)
            if self.server.operation_tracking and include_operation:
                self.server.operation_requests.append(value)

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/metadata":
            self.server.oauth_metadata += 1
            self.record({"method": "GET", "path": path, "status": 200})
            self.send_json(200, {
                "issuer": self.server.base_url,
                "authorization_endpoint": self.server.base_url + "/authorize",
                "token_endpoint": self.server.base_url + "/token",
                "response_types_supported": ["code"],
                "grant_types_supported": ["authorization_code", "refresh_token"],
                "token_endpoint_auth_methods_supported": ["none"],
                "code_challenge_methods_supported": ["S256"],
            })
            return
        if path == "/authorize":
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            redirect_uri = query.get("redirect_uri", [""])[0]
            redirect = urllib.parse.urlsplit(redirect_uri)
            state = query.get("state", [""])[0]
            challenge = query.get("code_challenge", [""])[0]
            checks = {
                "client": hmac.compare_digest(query.get("client_id", [""])[0], test_mcp_auth.CLIENT_ID),
                "response": query.get("response_type", [""])[0] == "code",
                "state": bool(state),
                "callback": redirect.scheme == "http"
                and redirect.hostname in ("127.0.0.1", "localhost")
                and bool(redirect.port) and redirect.path == "/callback",
                "resource": hmac.compare_digest(query.get("resource", [""])[0], self.server.mcp_url),
                "pkce": query.get("code_challenge_method", [""])[0] == "S256" and bool(challenge),
            }
            self.server.authorization = {"redirect": redirect_uri, "state": state,
                                         "challenge": challenge}
            self.server.oauth_checks.append(checks)
            self.record({"method": "GET", "path": path, "status": 302})
            location = redirect_uri + ("&" if redirect.query else "?") + urllib.parse.urlencode({
                "code": test_mcp_auth.AUTHORIZATION_CODE, "state": state,
            })
            self.send_response(302)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/mcp":
            self.send_empty(405)
            self.record({"method": "GET", "path": path, "status": 405}, include_operation=False)
            if self.server.operation_tracking:
                self.server.optional_gets.append({"method": "GET", "path": path, "status": 405})
            return
        self.send_empty(404)
        self.record({"method": "GET", "path": path, "status": 404})

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        if path == "/token":
            self.token_request(body)
            return
        if path == "/mcp":
            self.mcp_request(body)
            return
        self.send_empty(404)
        self.record({"method": "POST", "path": path, "status": 404})

    def do_DELETE(self):
        path = urllib.parse.urlsplit(self.path).path
        if path != "/mcp":
            self.send_empty(404)
            self.record({"method": "DELETE", "path": path, "status": 404})
            return
        label = self.server.token_label(self.bearer())
        session_id = self.headers.get("Mcp-Session-Id")
        session = (session_id == self.server.current_session_id
                   and self.server.current_session_id is not None
                   and self.server.current_session_owner is not None
                   and hmac.compare_digest(self.bearer(), self.server.current_session_owner))
        access = self.bearer()
        authorized = bool(access and self.server.accepted_access_token
                          and hmac.compare_digest(access, self.server.accepted_access_token))
        status = 200 if authorized and session else 401
        self.record({"method": "DELETE", "path": path, "status": status,
                     "bearer": label, "phase": self.server.phase, "session": session})
        if status == 200:
            self.server.current_session_id = None
            self.server.current_session_owner = None
        self.send_empty(status)

    def reject_method(self):
        path = urllib.parse.urlsplit(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        if length:
            self.rfile.read(length)
        self.send_empty(405)
        self.record({"method": self.command, "path": path, "status": 405})

    def do_PUT(self):
        self.reject_method()

    def do_PATCH(self):
        self.reject_method()

    def do_OPTIONS(self):
        self.reject_method()

    def do_HEAD(self):
        self.reject_method()

    def do_TRACE(self):
        self.reject_method()

    def token_request(self, body):
        form = urllib.parse.parse_qs(body.decode("utf-8"), keep_blank_values=True)
        grant = form.get("grant_type", [""])[0]
        if grant == "authorization_code":
            authorization = self.server.authorization or {}
            verifier = form.get("code_verifier", [""])[0]
            challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()) \
                .rstrip(b"=").decode("ascii")
            checks = {
                "grant": grant == "authorization_code",
                "code": hmac.compare_digest(form.get("code", [""])[0], test_mcp_auth.AUTHORIZATION_CODE),
                "client": hmac.compare_digest(form.get("client_id", [""])[0], test_mcp_auth.CLIENT_ID),
                "redirect": hmac.compare_digest(form.get("redirect_uri", [""])[0], authorization.get("redirect", "")),
                "pkce": hmac.compare_digest(challenge, authorization.get("challenge", "")),
                "auth_absent": self.headers.get("Authorization") is None,
            }
            self.server.oauth_checks.append(checks)
            self.record({"method": "POST", "path": "/token", "status": 200,
                         "phase": self.server.phase, "grant": grant,
                         "keys": sorted(form), "client": checks["client"],
                         "resource": hmac.compare_digest(form.get("resource", [""])[0],
                                                          self.server.mcp_url),
                         "token": "absent",
                         "auth": self.headers.get("Authorization") is not None})
            self.server.accepted_access_token = self.server.tokens["A"]
            self.send_json(200, {"access_token": self.server.tokens["A"],
                                 "refresh_token": self.server.tokens["R1"],
                                 "token_type": "Bearer"})
            return

        refresh = form.get("refresh_token", [""])[0]
        token_label = self.server.token_label(refresh)
        keys = sorted(form)
        checks = {
            "client": hmac.compare_digest(form.get("client_id", [""])[0], test_mcp_auth.CLIENT_ID),
            "resource": hmac.compare_digest(form.get("resource", [""])[0], self.server.mcp_url),
            "auth": self.headers.get("Authorization") is not None,
        }
        if self.server.phase == "rejected":
            status = 400
            self.server.invalid_grant_count += 1
            response = {"error": "invalid_grant"}
        elif self.server.phase == "unavailable":
            status = 503
            self.server.unavailable_count += 1
            response = None
        else:
            status = 200
            self.server.accepted_access_token = self.server.tokens["B"]
            response = {"access_token": self.server.tokens["B"],
                        "refresh_token": self.server.tokens["R2"], "token_type": "Bearer"}
        self.record({"method": "POST", "path": "/token", "status": status,
                     "phase": self.server.phase, "grant": grant, "keys": keys,
                     "client": checks["client"], "resource": checks["resource"],
                     "token": token_label, "auth": checks["auth"]})
        if status == 503:
            self.send_text(status, "temporarily_unavailable")
            return
        self.send_json(status, response)

    def mcp_request(self, body):
        try:
            request = json.loads(body) if body else {}
        except json.JSONDecodeError:
            request = {}
        method = request.get("method")
        bearer_value = self.bearer()
        bearer = self.server.token_label(bearer_value)
        session_id = self.headers.get("Mcp-Session-Id")
        session = (session_id == self.server.current_session_id
                   and self.server.current_session_id is not None
                   and self.server.current_session_owner is not None
                   and hmac.compare_digest(bearer_value, self.server.current_session_owner)
                   if method != "initialize" else session_id is not None)
        authorized = bool(bearer_value and self.server.accepted_access_token
                          and hmac.compare_digest(bearer_value, self.server.accepted_access_token))
        status = 401 if not authorized else 202 if method == "notifications/initialized" else 200
        with self.server.lock:
            self.server.mcp_observations.append({
                "method": method,
                "status": status,
                "phase": self.server.phase,
                "bearer_a": bool(bearer_value and hmac.compare_digest(
                    bearer_value, self.server.tokens["A"])),
                "session": session,
            })
        self.record({"method": "POST", "path": "/mcp", "status": status,
                     "rpc": method, "phase": self.server.phase,
                     "bearer": bearer, "session": session})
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
            session_id = secrets.token_urlsafe(24)
            while session_id in self.server.issued_session_ids or (
                    self.server.connection_id and hmac.compare_digest(session_id, self.server.connection_id)):
                session_id = secrets.token_urlsafe(24)
            self.server.current_session_id = session_id
            self.server.current_session_owner = bearer_value
            self.server.issued_session_ids.append(session_id)
            self.server.issued_session_bearers.append(bearer_value)
            self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"), "result": {
                "protocolVersion": request.get("params", {}).get("protocolVersion", "2025-11-25"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "fixture-mcp-refresh", "version": "1.0.0"},
            }}, headers={"Mcp-Session-Id": session_id})
            return
        if method == "tools/list":
            self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"),
                                 "result": {"tools": []}})
            return
        self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"),
                             "error": {"code": -32601, "message": "Method not found"}})

    def bearer(self):
        value = self.headers.get("Authorization", "")
        if value.startswith("Bearer "):
            return value[7:]
        return ""


class McpRefreshTests(unittest.TestCase):
    start_product = test_mcp_auth.McpAuthTests.start_product
    api_request = test_mcp_auth.McpAuthTests.api_request
    location_query = test_mcp_auth.McpAuthTests.location_query
    integration_data = test_mcp_auth.McpAuthTests.integration_data
    wait_discovery = test_mcp_auth.McpAuthTests.wait_discovery
    required_path = test_mcp_auth.McpAuthTests.required_path
    bridge_profiles = test_mcp_auth.McpAuthTests.bridge_profiles
    capture_bridge_profiles = test_mcp_auth.McpAuthTests.capture_bridge_profiles
    wait_bridge_profiles_removed = test_mcp_auth.McpAuthTests.wait_bridge_profiles_removed

    def setUp(self):
        test_mcp_auth.McpAuthTests.setUp(self)
        previous = self.provider
        previous.shutdown()
        previous.server_close()
        self.provider_thread.join(timeout=3)
        self.provider = RefreshProvider()
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.sse_response = None
        self.sse_thread = None
        self.sse_raw = bytearray()
        self.sse_error = None

    def tearDown(self):
        if self.sse_response is not None and self.sse_thread is not None and self.sse_thread.is_alive():
            self.sse_response.close()
            self.sse_thread.join(timeout=2)
        test_mcp_auth.McpAuthTests.tearDown(self)

    def cases(self):
        value = os.environ.get("OPENCODE_TEST_MCP_REFRESH_CASES")
        self.assertTrue(value and Path(value).is_absolute(),
                        "absolute OPENCODE_TEST_MCP_REFRESH_CASES is required")
        path = Path(value)
        self.assertTrue(path.is_file(), "MCP refresh public cases file is missing")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), CASES_SHA256,
                         "MCP refresh public cases SHA-256 mismatch")
        cases = json.loads(raw)
        self.assertEqual(set(cases), {"version", "profiles"}, "MCP refresh public cases shape")
        self.assertEqual(set(cases["profiles"]), {"success", "failure"},
                         "MCP refresh profile names")
        return cases

    def start_event_stream(self):
        request = urllib.request.Request(
            self.http_base + "/api/event?" + self.location_query(),
            headers={"Authorization": self.basic, "Accept": "text/event-stream"}, method="GET")
        response = urllib.request.urlopen(request, timeout=300)
        self.sse_response = response
        self.assertEqual(response.status, 200, "public event stream HTTP status")
        self.assertTrue(response.headers.get("Content-Type", "").lower().startswith("text/event-stream"),
                        "public event stream content type")
        self.sse_thread = threading.Thread(target=self.read_event_stream, daemon=True)
        self.sse_thread.start()

    def read_event_stream(self):
        try:
            while True:
                chunk = self.sse_response.read1(4096)
                if not chunk:
                    return
                self.sse_raw.extend(chunk)
        except Exception as error:
            self.sse_error = type(error).__name__

    def finish_event_stream(self):
        self.sse_thread.join(timeout=10)
        self.assertFalse(self.sse_thread.is_alive(), "event stream did not reach EOF after product close")
        self.assertIsNone(self.sse_error, "event stream ended with a read error")
        frames = []
        pending = bytes(self.sse_raw)
        while pending:
            positions = [(pending.find(separator), separator)
                         for separator in (b"\r\n\r\n", b"\n\n") if pending.find(separator) >= 0]
            if not positions:
                frames.append(pending)
                break
            position, separator = min(positions, key=lambda item: item[0])
            frames.append(pending[:position])
            pending = pending[position + len(separator):]
        self.sse_events = []
        for frame in frames:
            data = [line[5:].lstrip(b" ") for line in frame.replace(b"\r\n", b"\n").split(b"\n")
                    if line.startswith(b"data:")]
            if not data:
                continue
            event = json.loads(b"\n".join(data))
            self.assertTrue(isinstance(event, dict), "event stream data was not a JSON object")
            self.sse_events.append(event)

    def oauth_login(self, profile_name):
        self.start_product(profile_name=profile_name)
        self.start_event_stream()
        _records, integration = self.wait_discovery()
        integration_id = integration.get("id", integration.get("integrationID"))
        self.assertTrue(isinstance(integration_id, str) and integration_id,
                        "MCP OAuth integration ID is missing")
        methods = [method for method in integration.get("methods", [])
                   if isinstance(method, dict) and method.get("type") == "oauth"]
        self.assertEqual(len(methods), 1, "MCP OAuth method was not unique")
        method_id = methods[0].get("id")
        self.assertTrue(isinstance(method_id, str) and method_id, "MCP OAuth method ID is missing")
        query = self.location_query()
        status, response = self.api_request(
            "POST", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "/connect/oauth?" + query, {"methodID": method_id, "label": "MCP auth fixture"})
        self.assertEqual(status, 200, "public OAuth login start failed")
        attempt = self.integration_data(response)
        attempt_id = attempt.get("attemptID") if isinstance(attempt, dict) else None
        auth_url = attempt.get("url") if isinstance(attempt, dict) else None
        self.assertTrue(isinstance(attempt_id, str) and attempt_id, "OAuth attempt ID is missing")
        self.assertTrue(isinstance(auth_url, str) and auth_url, "OAuth authorization URL is missing")
        initial_time = copy.deepcopy(attempt.get("time"))
        self.assertTrue(isinstance(initial_time, dict) and initial_time,
                        "OAuth attempt time is missing")
        attempt_path = "/api/integration/" + urllib.parse.quote(integration_id, safe="") \
            + "/connect/oauth/" + urllib.parse.quote(attempt_id, safe="") + "?" + query

        auth = urllib.parse.urlsplit(auth_url)
        self.assertEqual(auth.scheme, "http", "OAuth URL was not loopback HTTP")
        self.assertEqual(auth.hostname, "127.0.0.1", "OAuth URL host mismatch")
        self.assertEqual(auth.port, self.provider.server_address[1], "OAuth URL port mismatch")
        self.assertEqual(auth.path, "/authorize", "OAuth URL path mismatch")
        opener = urllib.request.build_opener(test_mcp_auth.NoRedirectHandler())
        try:
            with opener.open(auth_url, timeout=5) as response:
                redirect_status = response.status
                redirect_location = response.headers.get("Location", "")
        except urllib.error.HTTPError as error:
            redirect_status = error.code
            redirect_location = error.headers.get("Location", "")
            error.close()
        self.assertEqual(redirect_status, 302, "controlled authorization request did not redirect")
        callback = urllib.parse.urlsplit(redirect_location)
        self.assertEqual(callback.scheme, "http", "OAuth callback did not use loopback HTTP")
        self.assertIn(callback.hostname, ("127.0.0.1", "localhost"), "OAuth callback left loopback")
        self.assertEqual(callback.path, "/callback", "OAuth callback path mismatch")
        callback_query = urllib.parse.parse_qs(callback.query)
        self.assertTrue(hmac.compare_digest(callback_query.get("code", [""])[0],
                                             test_mcp_auth.AUTHORIZATION_CODE),
                        "controlled OAuth callback code mismatch")
        auth_query = urllib.parse.parse_qs(auth.query)
        self.assertTrue(hmac.compare_digest(callback_query.get("state", [""])[0],
                                             auth_query.get("state", [""])[0]),
                        "OAuth callback state mismatch")
        try:
            with urllib.request.urlopen(redirect_location, timeout=5) as response:
                landing_status = response.status
                landing = response.read()
        except Exception:
            self.fail("OAuth callback landing response failed")
        self.assertEqual(landing_status, 200, "OAuth callback landing response status")
        self.assertFalse(self.provider.tokens["A"].encode() in landing,
                         "OAuth callback landing exposed access token")

        deadline = time.monotonic() + 20
        completed = None
        while time.monotonic() < deadline:
            status, state_response = self.api_request(
                "GET", attempt_path,
                timeout=min(10, max(0.1, deadline - time.monotonic())))
            self.assertEqual(status, 200, "OAuth attempt polling failed")
            state = self.integration_data(state_response)
            self.assertEqual(state.get("time"), initial_time, "OAuth attempt time changed during login")
            if state.get("status") == "complete":
                completed = state
                break
            self.assertEqual(state.get("status"), "pending", "OAuth attempt returned unexpected state")
            time.sleep(0.05)
        self.assertIsInstance(completed, dict, "OAuth attempt did not complete before deadline")
        self.assertEqual(completed.get("time"), initial_time, "completed OAuth attempt time changed")

        status, integration_response = self.api_request(
            "GET", "/api/integration/" + urllib.parse.quote(integration_id, safe="") + "?" + query)
        self.assertEqual(status, 200, "connected integration detail request failed")
        connected = self.integration_data(integration_response)
        connections = connected.get("connections", [])
        self.assertEqual(len(connections), 1, "OAuth login did not create exactly one connection")
        self.assertEqual(connections[0].get("type"), "credential")
        self.assertEqual(connections[0].get("label"), "MCP auth fixture")
        self.assertEqual(connections[0].get("method"), "oauth")
        connection_id = connections[0].get("id")
        self.assertTrue(isinstance(connection_id, str) and connection_id,
                        "OAuth credential connection ID is missing")
        self.provider.connection_id = connection_id
        status, mcp_response = self.api_request("GET", "/api/mcp?" + query)
        self.assertEqual(status, 200, "connected MCP status request failed")
        mcp_entries = self.integration_data(mcp_response)
        connected_echo = [entry for entry in mcp_entries if isinstance(entry, dict)
                          and entry.get("name") == "echo"]
        self.assertEqual(len(connected_echo), 1, "connected MCP entry was not unique")
        self.assertEqual(connected_echo[0].get("status", {}).get("status"), "connected",
                         "OAuth login did not produce connected MCP status")
        self.assertEqual(connected_echo[0].get("integrationID"), integration_id,
                         "connected MCP entry used a different integration")
        with self.provider.lock:
            initial_observations = list(self.provider.mcp_observations)
        initial_transport = [(item["method"], item["status"], item["session"])
                             for item in initial_observations
                             if item["phase"] == "oauth" and item["bearer_a"]
                             and item["method"] in ("initialize", "notifications/initialized", "tools/list")]
        self.assertEqual(initial_transport, [
            ("initialize", 200, False),
            ("notifications/initialized", 202, True),
            ("tools/list", 200, True),
        ], "initial Bearer A MCP sequence mismatch")
        with self.provider.lock:
            checks = list(self.provider.oauth_checks)
        self.assertTrue(checks and all(all(check.values()) for check in checks),
                        "OAuth client, callback, resource, authorization code, or PKCE check failed")
        self.assertGreater(self.provider.oauth_metadata, 0, "OAuth metadata was not requested")

        callback_port = callback.port
        self.assertIsNotNone(callback_port)
        try:
            probe = socket.create_connection((callback.hostname, callback_port), timeout=0.3)
            probe.close()
            callback_open = True
        except OSError:
            callback_open = False
        self.assertFalse(callback_open, "OAuth callback listener remained open after completion")

        self.provider.operation_tracking = True
        return integration_id, attempt_path, initial_time, copy.deepcopy(connections), connection_id

    def operation_requests_since(self, index):
        with self.provider.request_lock:
            return self.provider.operation_requests[index:], len(self.provider.operation_requests)

    def command(self, operation):
        self.provider.phase = operation["phase"]
        self.provider.accepted_access_token = {
            "detach-a": self.provider.tokens["A"], "rotate": self.provider.tokens["B"],
            "detach-b": self.provider.tokens["B"], "rejected": None,
            "unavailable": self.provider.tokens["B"], "recover": self.provider.tokens["B"],
        }[operation["phase"]]
        path = "/api/experimental/mcp/echo/" + operation["command"] + "?" + self.location_query()
        request = urllib.request.Request(
            self.http_base + path, data=b"{}",
            headers={"Authorization": self.basic, "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=10) as response:
            body = response.read()
            self.api_bodies.append(body)
            status = response.status
        self.assertEqual(status, operation["http"], operation["phase"] + " command HTTP status")
        self.assertEqual(body, b"", operation["phase"] + " command response body")

    def wait_public_state(self, integration_id, operation, original_connections, connection_id):
        deadline = time.monotonic() + 35
        query = self.location_query()
        detail_path = "/api/integration/" + urllib.parse.quote(integration_id, safe="") + "?" + query
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, operation["phase"] + " state poll window expired")
            status, mcp_response = self.api_request(
                "GET", "/api/mcp?" + query, timeout=min(10, remaining))
            self.assertEqual(status, 200, operation["phase"] + " MCP status request failed")
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, operation["phase"] + " state poll window expired")
            status, integration_response = self.api_request(
                "GET", detail_path, timeout=min(10, remaining))
            self.assertEqual(status, 200, operation["phase"] + " integration request failed")
            if time.monotonic() > deadline:
                self.fail(operation["phase"] + " state polling exceeded 35 seconds")
            entries = self.integration_data(mcp_response)
            echo = [entry for entry in entries if isinstance(entry, dict) and entry.get("name") == "echo"]
            self.assertEqual(len(echo), 1, operation["phase"] + " MCP entry was not unique")
            status_record = echo[0].get("status", {})
            integration = self.integration_data(integration_response)
            connections = integration.get("connections", []) if isinstance(integration, dict) else []
            connections_match = (connections == original_connections if operation["connections"] == "same"
                                 else connections == [])
            if status_record == operation["status"] and connections_match:
                if operation["connections"] == "same":
                    self.assertEqual(connections[0].get("id"), connection_id,
                                     operation["phase"] + " credential connection ID changed")
                return connections
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail(operation["phase"] + " public state did not settle within 35 seconds")

    def check_attempt_unchanged(self, attempt_path, initial_time):
        status, response = self.api_request("GET", attempt_path)
        self.assertEqual(status, 200, "original OAuth attempt read failed")
        attempt = self.integration_data(response)
        self.assertEqual(attempt.get("status"), "complete", "original OAuth attempt lost complete state")
        self.assertEqual(attempt.get("time"), initial_time, "original OAuth attempt time changed")

    def close_product_safely(self, timeout=10):
        profiles = self.capture_bridge_profiles()
        request = urllib.request.Request(
            self.http_base + "/experimental/m2/command",
            data=json.dumps({"id": "close", "op": "close"}).encode(),
            headers={"Authorization": "Bearer " + self.token,
                     "Content-Type": "application/json"}, method="POST")
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                self.api_bodies.append(raw)
                status = response.status
        except Exception:
            self.fail("M2 close request failed")
        self.assertEqual(status, 200, "M2 close HTTP status")
        try:
            result = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.fail("M2 close response was not JSON")
        self.assertTrue(result == {"id": "close", "ok": True, "result": None},
                        "M2 close response mismatch")
        deadline = started + timeout
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "M2 close deadline expired before product exit")
        self.assertEqual(self.process.wait(timeout=remaining), 0, "product exit status mismatch")
        self.stdout_capture.thread.join(timeout=max(0, deadline - time.monotonic()))
        self.stderr_capture.thread.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.stdout_capture.thread.is_alive(), "stdout capture did not reach EOF")
        self.assertFalse(self.stderr_capture.thread.is_alive(), "stderr capture did not reach EOF")
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream is not None and not stream.closed:
                stream.close()
        self.wait_bridge_profiles_removed(profiles, deadline)
        self.assertLessEqual(time.monotonic() - started, timeout,
                             "M2 close and cleanup exceeded ten seconds")

    def check_secrets_absent(self):
        secret_values = [test_mcp_auth.AUTHORIZATION_CODE.encode(),
                         *(value.encode() for value in self.provider.tokens.values())]
        api_output = b"\n".join(self.api_bodies)
        provider_output = json.dumps({"requests": self.provider.all_requests,
                                      "oauth_checks": self.provider.oauth_checks},
                                     separators=(",", ":")).encode()
        log_output = b"".join(capture.bytes() for capture in self.output_captures)
        event_output = bytes(self.sse_raw)
        all_outputs = api_output + provider_output + log_output + event_output
        for secret_value in secret_values:
            self.assertFalse(secret_value in all_outputs, "OAuth secret appeared in a public output channel")
        self.assertFalse(any(request.get("path", "").startswith("/v1")
                             for request in self.provider.all_requests),
                         "test unexpectedly contacted the model fixture")
        self.assertTrue(all(isinstance(event.get("type"), str) and event["type"]
                            and isinstance(event.get("data"), dict) for event in self.sse_events),
                        "public SSE event shape mismatch")

    def run_profile(self, name):
        cases = self.cases()
        profile = cases["profiles"][name]
        integration_id, attempt_path, initial_time, initial_connections, connection_id = self.oauth_login(
            "mcp-refresh-" + name)
        cursor = 0
        for operation in profile["operations"]:
            self.command(operation)
            connections = self.wait_public_state(integration_id, operation, initial_connections, connection_id)
            observed, cursor = self.operation_requests_since(cursor)
            self.assertEqual(observed, operation["requests"],
                             operation["phase"] + " provider request sequence mismatch")
            if operation["phase"] == "rejected":
                self.assertEqual(self.provider.invalid_grant_count, 1,
                                 "refresh rejection did not return invalid_grant")
            if operation["phase"] == "unavailable":
                self.assertEqual(self.provider.unavailable_count, 1,
                                 "temporary token failure did not return HTTP 503")
                self.assertTrue(connections == initial_connections,
                                "temporary token failure discarded the saved connection")
            if operation["phase"] == "recover":
                self.assertTrue(connections == initial_connections,
                                "recovery replaced the saved credential connection")
                self.assertEqual(connections[0].get("id"), connection_id,
                                 "recovery changed the credential connection ID")
        self.check_attempt_unchanged(attempt_path, initial_time)
        self.assertTrue(all(request.get("status") == 405 for request in self.provider.optional_gets),
                        "optional MCP GET did not return 405")
        close = profile["close"]
        self.provider.phase = close[0]["phase"] if close else "close"
        self.provider.accepted_access_token = self.provider.tokens["B"] if name == "failure" else None
        self.close_product_safely()
        observed_close, cursor = self.operation_requests_since(cursor)
        self.assertEqual(observed_close, close,
                         "provider close request sequence mismatch")
        if name == "success":
            self.assertEqual(self.provider.invalid_grant_count, 1,
                             "success profile did not finish with invalid_grant")
        self.assertTrue(len(self.provider.issued_session_ids) >= 2
                        and len(set(self.provider.issued_session_ids)) == len(self.provider.issued_session_ids),
                        "successful MCP initialize calls did not issue fresh session IDs")
        self.assertTrue(all(any(hmac.compare_digest(owner, self.provider.tokens[label])
                                for label in ("A", "B"))
                            for owner in self.provider.issued_session_bearers),
                        "MCP session ID was not associated with an accepted access token")
        self.assertTrue(all(not hmac.compare_digest(session_id, connection_id)
                            for session_id in self.provider.issued_session_ids),
                        "MCP session ID matched the credential connection ID")
        self.finish_event_stream()
        self.check_secrets_absent()

    def test_refresh_rotation_then_invalid_grant(self):
        self.run_profile("success")

    def test_refresh_temporary_failure_and_recovery(self):
        self.run_profile("failure")


if __name__ == "__main__":
    unittest.main()
