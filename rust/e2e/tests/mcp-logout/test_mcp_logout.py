"""Public MCP credential persistence, logout, and database isolation."""

import base64
import hashlib
import hmac
import http.server
import json
import os
import secrets
import subprocess
import threading
import time
import unittest
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import test_mcp_auth
import test_mcp_refresh


LOGOUT_CASES_SHA256 = "5ada21f667a064cc4a002c7f542e7a26cda19e99003cf128c4de26f75efdb0ba"
REFRESH_CASES_SHA256 = test_mcp_refresh.CASES_SHA256


class LogoutHandler(test_mcp_refresh.RefreshHandler):
    def do_DELETE(self):
        if self.server.phase != "remove" or self.headers.get("Authorization") is not None:
            super().do_DELETE()
            return
        path = urllib.parse.urlsplit(self.path).path
        if path != "/mcp":
            self.send_empty(404)
            self.record({"method": "DELETE", "path": path, "status": 404})
            return
        owner = self.server.current_session_owner
        session = (self.headers.get("Mcp-Session-Id") == self.server.current_session_id
                   and self.server.current_session_id is not None
                   and owner is not None
                   and hmac.compare_digest(owner, self.server.tokens["B"]))
        status = 200 if session else 401
        self.record({"method": "DELETE", "path": path, "status": status,
                     "bearer": "absent", "phase": self.server.phase, "session": session})
        if status == 200:
            self.server.current_session_id = None
            self.server.current_session_owner = None
        self.send_empty(status)


class LogoutProvider(test_mcp_refresh.RefreshProvider):
    def __init__(self):
        super().__init__()
        self.RequestHandlerClass = LogoutHandler


class McpLogoutTests(unittest.TestCase):
    required_path = test_mcp_auth.McpAuthTests.required_path
    api_request = test_mcp_auth.McpAuthTests.api_request
    location_query = test_mcp_auth.McpAuthTests.location_query
    integration_data = test_mcp_auth.McpAuthTests.integration_data
    wait_discovery = test_mcp_auth.McpAuthTests.wait_discovery
    bridge_profiles = test_mcp_auth.McpAuthTests.bridge_profiles
    capture_bridge_profiles = test_mcp_auth.McpAuthTests.capture_bridge_profiles
    wait_bridge_profiles_removed = test_mcp_auth.McpAuthTests.wait_bridge_profiles_removed

    oauth_login = test_mcp_refresh.McpRefreshTests.oauth_login
    refresh_command = test_mcp_refresh.McpRefreshTests.command
    read_event_stream = test_mcp_refresh.McpRefreshTests.read_event_stream
    wait_public_state = test_mcp_refresh.McpRefreshTests.wait_public_state
    check_attempt_unchanged = test_mcp_refresh.McpRefreshTests.check_attempt_unchanged
    operation_requests_since = test_mcp_refresh.McpRefreshTests.operation_requests_since

    def setUp(self):
        test_mcp_refresh.McpRefreshTests.setUp(self)
        previous = self.provider
        previous.shutdown()
        previous.server_close()
        self.provider_thread.join(timeout=3)
        self.provider = LogoutProvider()
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.shared_area = self.root / "mcp-logout"
        self.product_root = self.shared_area / "project"
        self.control_dir = self.shared_area / "control"
        self.config_path = self.control_dir / "config.json"
        self.policy_path = self.control_dir / "policy.json"
        self.instructions_path = self.control_dir / "instructions"
        self.main_db = self.control_dir / "primary.sqlite"
        self.control_db = self.control_dir / "isolated.sqlite"
        self.contexts = {}
        self.runtime_tokens = {}
        self.event_outputs = []
        self.closed_profiles = []
        self.inputs_prepared = False
        self.input_config_bytes = None
        self.input_policy_bytes = None
        self.input_root_snapshot = None

    def tearDown(self):
        test_mcp_refresh.McpRefreshTests.tearDown(self)

    def load_cases(self, env_name, expected_hash):
        value = os.environ.get(env_name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + env_name + " is required")
        path = Path(value)
        self.assertTrue(path.is_file(), env_name + " must be a file")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), expected_hash, env_name + " SHA-256 mismatch")
        return path, json.loads(raw)

    def prepare_static_inputs(self):
        self.control_dir.mkdir(parents=True, exist_ok=True)
        self.product_root.mkdir(parents=True, exist_ok=True)
        self.assertEqual(list(self.product_root.iterdir()), [], "source ROOT must start empty")
        self.assertFalse(self.config_path.exists(), "CONFIG input already exists")
        self.assertFalse(self.policy_path.exists(), "POLICY input already exists")
        self.instructions_path.mkdir(parents=True, exist_ok=True)
        self.assertEqual(list(self.instructions_path.iterdir()), [], "instruction-config must start empty")
        config = {
            "mcp": {"servers": {"echo": {
                "type": "remote", "url": self.provider.mcp_url,
                "protocol": "legacy", "codemode": False,
                "oauth": {"client_id": test_mcp_auth.CLIENT_ID,
                          "auth_server_metadata_url": self.provider.base_url + "/metadata"},
            }}},
            "sandbox": {"enabled": True,
                        "network": {"tools": "none", "mcp": {"allow": ["echo"]}}},
        }
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        self.policy_path.write_text(json.dumps({"enabled": True, "allow": ["echo"]}),
                                    encoding="utf-8")
        self.input_config_bytes = self.config_path.read_bytes()
        self.input_policy_bytes = self.policy_path.read_bytes()
        self.input_root_snapshot = self.snapshot_root(self.product_root)
        self.inputs_prepared = True

    def snapshot_root(self, root):
        snapshot = {}
        for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                snapshot[relative] = ("symlink", os.readlink(path))
                continue
            if path.is_dir():
                snapshot[relative] = ("directory",)
                continue
            if path.is_file():
                snapshot[relative] = ("file", path.read_bytes())
                continue
            snapshot[relative] = ("other",)
        return snapshot

    def assert_static_inputs_unchanged(self):
        self.assertTrue(self.inputs_prepared, "static input snapshots were not prepared")
        self.assertTrue(self.config_path.is_file() and not self.config_path.is_symlink(),
                        "CONFIG input disappeared or changed type")
        self.assertTrue(self.policy_path.is_file() and not self.policy_path.is_symlink(),
                        "POLICY input disappeared or changed type")
        self.assertTrue(self.config_path.read_bytes() == self.input_config_bytes,
                        "CONFIG input bytes changed")
        self.assertTrue(self.policy_path.read_bytes() == self.input_policy_bytes,
                        "POLICY input bytes changed")
        self.assertTrue(self.product_root.is_dir() and not self.product_root.is_symlink(),
                        "source ROOT disappeared or changed type")
        self.assertTrue(self.snapshot_root(self.product_root) == self.input_root_snapshot,
                        "source ROOT contents changed")
        self.assertTrue(self.instructions_path.is_dir() and not self.instructions_path.is_symlink(),
                        "instruction-config disappeared or changed type")
        self.assertEqual(list(self.instructions_path.iterdir()), [],
                         "instruction-config contents changed")

    def start_product(self, profile_name="logout", database="primary", environment="shared"):
        if not self.inputs_prepared:
            self.prepare_static_inputs()
        else:
            self.assert_static_inputs_unchanged()
        control = self.control_dir
        root = self.product_root.resolve()
        home = control / environment / "home"
        xdg = {name: control / environment / name for name in (
            "xdg-config", "xdg-data", "xdg-cache", "xdg-state",
        )}
        tmp = control / environment / "tmp"
        for path in (home, tmp, *xdg.values()):
            path.mkdir(parents=True, exist_ok=True)
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        self.assertTrue(binary.is_file(), "OPENCODE_RUST_BIN must be a file")
        self.assertTrue(bun.is_file(), "OPENCODE_BUN must be a file")
        self.assertTrue(host.is_file(), "OPENCODE_BRIDGE_HOST must be a file")
        database_path = self.main_db if database == "primary" else self.control_db
        if environment not in self.runtime_tokens:
            self.runtime_tokens[environment] = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        token = self.runtime_tokens[environment]
        command = [
            str(binary), "serve", "--port", "0", "--db", str(database_path),
            "--directory", str(root), "--base-url", self.provider.base_url + "/v1",
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "read",
            "--max-steps", "2", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(self.instructions_path), "--mcp-policy", str(self.policy_path),
        ]
        environment_values = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg["xdg-config"]),
            "XDG_DATA_HOME": str(xdg["xdg-data"]),
            "XDG_CACHE_HOME": str(xdg["xdg-cache"]),
            "XDG_STATE_HOME": str(xdg["xdg-state"]),
            "TMPDIR": str(tmp),
            "OPENCODE_CONFIG": str(self.config_path),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        process = subprocess.Popen(command, cwd=root, env=environment_values,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE)
        self.process = process
        self.stdout_capture = test_mcp_auth.CaptureStream(process.stdout, parse_json=True)
        self.stderr_capture = test_mcp_auth.CaptureStream(process.stderr)
        self.output_captures.extend((self.stdout_capture, self.stderr_capture))
        ready = None
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            event = self.stdout_capture.event(timeout=max(0.01, deadline - time.monotonic()))
            if event.get("event") == "ready":
                ready = event
                break
        self.assertTrue(isinstance(ready, dict) and isinstance(ready.get("url"), str),
                        "serve ready event did not contain HTTP URL")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertIn(parsed.scheme, ("http", "https"), "ready URL scheme")
        self.http_base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.project = root
        self.tmp = tmp
        self.profile_root = control / environment
        self.token = token
        self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
        self.current_process_name = profile_name
        context = {
            "root": root, "db": database_path, "config": self.config_path,
            "policy": self.policy_path, "instructions": self.instructions_path,
            "home": home, "tmp": tmp, "xdg": xdg,
        }
        self.contexts[profile_name] = context
        return context

    def start_event_stream(self):
        self.sse_raw = bytearray()
        self.sse_error = None
        test_mcp_refresh.McpRefreshTests.start_event_stream(self)

    def finish_current_event_stream(self):
        test_mcp_refresh.McpRefreshTests.finish_event_stream(self)
        self.event_outputs.append(bytes(self.sse_raw))
        self.sse_response.close()

    def close_product_safely(self, timeout=10):
        test_mcp_refresh.McpRefreshTests.close_product_safely(self, timeout)
        self.closed_profiles.append(self.current_process_name)
        self.assert_static_inputs_unchanged()

    def start_public_process(self, profile_name, database="primary", environment="shared"):
        context = self.start_product(profile_name, database, environment)
        self.start_event_stream()
        return context

    def integration_record(self, integration_id=None):
        status, response = self.api_request("GET", "/api/integration?" + self.location_query())
        self.assertEqual(status, 200, "public integration list request failed")
        records = self.integration_data(response)
        self.assertTrue(isinstance(records, list), "public integration list was not an array")
        matches = [record for record in records if isinstance(record, dict)
                   and record.get("name") == "echo"
                   and record.get("metadata", {}).get("source") == "mcp"
                   and (record.get("id", record.get("integrationID")) == integration_id
                        if integration_id else True)]
        self.assertEqual(len(matches), 1, "echo integration was not unique")
        return matches[0]

    def integration_detail(self, integration_id):
        status, response = self.api_request(
            "GET", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "?" + self.location_query())
        self.assertEqual(status, 200, "public integration detail request failed")
        return self.integration_data(response)

    def mcp_status(self, expected_status, integration_id=None):
        status, response = self.api_request("GET", "/api/mcp?" + self.location_query())
        self.assertEqual(status, 200, "public MCP status request failed")
        entries = self.integration_data(response)
        matches = [entry for entry in entries if isinstance(entry, dict) and entry.get("name") == "echo"]
        self.assertEqual(len(matches), 1, "echo MCP entry was not unique")
        self.assertEqual(matches[0].get("status"), expected_status, "public MCP status mismatch")
        if integration_id is not None:
            self.assertEqual(matches[0].get("integrationID"), integration_id,
                             "MCP provider used a different integration")

    def credential_fields(self, record):
        connections = record.get("connections", []) if isinstance(record, dict) else []
        self.assertEqual(len(connections), 1, "saved MCP credential connection was missing")
        connection = connections[0]
        self.assertEqual(connection.get("type"), "credential")
        return {"id": connection.get("id"), "label": connection.get("label"),
                "method": connection.get("method")}

    def assert_same_credential(self, record, expected):
        actual = self.credential_fields(record)
        self.assertTrue(actual == expected, "MCP credential ID, label, or method changed")

    def assert_empty_connections(self, record, label):
        self.assertTrue(isinstance(record, dict) and "connections" in record,
                        label + " omitted the connections field")
        self.assertIsInstance(record["connections"], list, label + " connections were not an array")
        self.assertEqual(record["connections"], [], label + " connections were not empty")

    def assert_api_delete_204(self, credential_id):
        status, response = self.api_request(
            "DELETE", "/api/credential/" + urllib.parse.quote(credential_id, safe="")
            + "?" + self.location_query())
        self.assertEqual(status, 204, "credential DELETE HTTP status")
        self.assertIsNone(response, "credential DELETE response body")

    def assert_control_requests(self, requests):
        allowed = {("GET", "/metadata"), ("GET", "/mcp"), ("POST", "/mcp")}
        forbidden_labels = {"A", "B", "R1", "R2"}
        anonymous_initializes = []
        for request in requests:
            self.assertIn((request.get("method"), request.get("path")), allowed,
                          "isolated database made an unexpected provider request")
            self.assertNotIn(request.get("bearer"), forbidden_labels,
                             "isolated database sent a saved access token")
            self.assertNotIn(request.get("token"), forbidden_labels,
                             "isolated database sent a saved refresh token")
            if request.get("method") == "GET" and request.get("path") == "/mcp":
                self.assertEqual(request.get("status"), 405, "optional MCP GET status")
            if request.get("method") == "POST" and request.get("path") == "/mcp":
                is_anonymous_initialize = (request.get("rpc") == "initialize"
                                           and request.get("status") == 401
                                           and request.get("bearer") == "absent"
                                           and request.get("session") is False)
                self.assertTrue(is_anonymous_initialize,
                                "isolated database made a non-anonymous MCP request")
                anonymous_initializes.append(request)
        self.assertTrue(anonymous_initializes,
                        "isolated database did not make an anonymous initialize")

    def assert_no_model_request(self, requests):
        self.assertFalse(any(request.get("path", "").startswith("/v1") for request in requests),
                         "test unexpectedly contacted the model fixture")

    def check_all_secrets_absent(self, cases_paths):
        secret_values = [test_mcp_auth.AUTHORIZATION_CODE.encode(),
                         *(value.encode() for value in self.provider.tokens.values()),
                         *(value.encode() for value in self.runtime_tokens.values())]
        api_output = b"\n".join(self.api_bodies)
        provider_output = json.dumps({"requests": self.provider.all_requests,
                                      "oauth_checks": self.provider.oauth_checks},
                                     separators=(",", ":")).encode()
        log_output = b"".join(capture.bytes() for capture in self.output_captures)
        event_output = b"".join(self.event_outputs)
        all_outputs = api_output + provider_output + log_output + event_output
        for secret_value in secret_values:
            self.assertFalse(secret_value in all_outputs,
                             "OAuth secret appeared in a public output channel")
        self.assert_no_model_request(self.provider.all_requests)
        for path, digest in cases_paths:
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest,
                             "public cases input changed")

    def close_current_product(self, expected_requests, cursor):
        self.close_product_safely()
        observed, cursor = self.operation_requests_since(cursor)
        self.assertEqual(observed, expected_requests, "provider close request sequence mismatch")
        self.finish_current_event_stream()
        return cursor

    def test_oauth_persistence_logout_and_database_isolation(self):
        logout_path, cases = self.load_cases("OPENCODE_TEST_MCP_LOGOUT_CASES", LOGOUT_CASES_SHA256)
        refresh_path, refresh_cases = self.load_cases(
            "OPENCODE_TEST_MCP_REFRESH_CASES", REFRESH_CASES_SHA256)
        self.assertEqual(set(cases), {"version", "A", "B", "C"}, "logout public cases shape")
        self.assertEqual(set(refresh_cases), {"version", "profiles"}, "refresh public cases shape")

        integration_id, attempt_path, initial_time, initial_connections, connection_id = self.oauth_login(
            "A")
        main_context = self.contexts["A"]
        self.assertEqual(initial_connections[0].get("id"), connection_id,
                         "initial connection ID did not match public OAuth result")
        cursor = len(self.provider.operation_requests)
        optional_cursor = len(self.provider.optional_gets)
        for operation in cases["A"]["operations"]:
            self.refresh_command(operation)
            self.wait_public_state(integration_id, operation, initial_connections, connection_id)
            observed, cursor = self.operation_requests_since(cursor)
            self.assertEqual(observed, operation["requests"],
                             operation["phase"] + " provider request sequence mismatch")
            self.assertTrue(all(item.get("status") == 405
                                for item in self.provider.optional_gets[optional_cursor:]),
                            "optional MCP GET did not return 405")
            optional_cursor = len(self.provider.optional_gets)
        self.check_attempt_unchanged(attempt_path, initial_time)
        a_close = cases["A"]["close"]
        self.provider.phase = a_close[0]["phase"] if a_close else "close-a"
        self.provider.accepted_access_token = self.provider.tokens["B"]
        cursor = self.close_current_product(a_close, cursor)

        control_start = len(self.provider.all_requests)
        control_optional_start = len(self.provider.optional_gets)
        self.provider.phase = "control"
        self.provider.accepted_access_token = None
        control_context = self.start_public_process("control", database="control", environment="shared")
        self.wait_discovery()
        control_record = self.integration_record()
        control_id = control_record.get("id", control_record.get("integrationID"))
        self.assertTrue(isinstance(control_id, str) and control_id,
                        "isolated database integration ID was missing")
        control_detail = self.integration_detail(control_id)
        self.assert_empty_connections(control_record, "isolated database integration list")
        self.assert_empty_connections(control_detail, "isolated database integration detail")
        self.wait_public_state(
            control_id,
            {"phase": "control", "status": {"status": "needs_auth", "error": "Unauthorized"},
             "connections": "empty"}, [], control_id)
        self.provider.phase = "close-control"
        self.close_current_product([], len(self.provider.operation_requests))
        with self.provider.request_lock:
            control_requests = list(self.provider.all_requests[control_start:])
        self.assert_control_requests(control_requests)
        self.assertTrue(all(item.get("status") == 405
                            for item in self.provider.optional_gets[control_optional_start:]),
                        "control optional MCP GET did not return 405")
        self.assertEqual(control_context["root"], main_context["root"])
        self.assertEqual(control_context["config"], main_context["config"])
        self.assertEqual(control_context["home"], main_context["home"])
        self.assertEqual(control_context["tmp"], main_context["tmp"])
        self.assertEqual(control_context["xdg"], main_context["xdg"])
        self.assertEqual(control_context["policy"], main_context["policy"])
        self.assertEqual(control_context["instructions"], main_context["instructions"])
        self.assertTrue(control_context["db"] != main_context["db"],
                        "control database was not distinct")

        self.provider.phase = "restored"
        self.provider.accepted_access_token = self.provider.tokens["B"]
        b_optional_start = len(self.provider.optional_gets)
        cursor = len(self.provider.operation_requests)
        b_context = self.start_public_process("B", environment="B")
        integration = self.wait_discovery()[1]
        self.assertEqual(integration.get("id", integration.get("integrationID")), integration_id,
                         "B integration ID changed")
        self.assert_same_credential(integration, self.credential_fields_from(initial_connections))
        self.wait_public_state(integration_id, {
            "phase": "restored", "status": cases["B"]["status"], "connections": "same",
        }, initial_connections, connection_id)
        detail = self.integration_detail(integration_id)
        self.assert_same_credential(detail, self.credential_fields_from(initial_connections))
        self.assertEqual(b_context["root"], main_context["root"])
        self.assertEqual(b_context["db"], main_context["db"])
        self.assertEqual(b_context["config"], main_context["config"])
        observed, cursor = self.operation_requests_since(cursor)
        self.assertEqual(observed, cases["B"]["requests"], "B startup provider requests mismatch")
        self.assertTrue(all(item.get("status") == 405
                            for item in self.provider.optional_gets[b_optional_start:]),
                        "B optional MCP GET did not return 405")

        b_initial_connections = initial_connections
        for index, operation in enumerate(cases["B"]["operations"]):
            self.provider.phase = operation["phase"]
            self.assert_api_delete_204(connection_id)
            profile = {"phase": operation["phase"], "status": operation["status"],
                       "connections": operation["connections"]}
            current_connections = self.wait_public_state(
                integration_id, profile, b_initial_connections, connection_id)
            if index == 0:
                self.assert_empty_connections(self.integration_record(integration_id),
                                              "B integration list after logout")
                self.assert_empty_connections(self.integration_detail(integration_id),
                                              "B integration detail after logout")
            observed, cursor = self.operation_requests_since(cursor)
            self.assertEqual(observed, operation["requests"],
                             operation["phase"] + " provider request sequence mismatch")
        self.assertEqual(current_connections, [], "credential connections were not empty")
        b_close = cases["B"]["close"]
        self.provider.phase = "close-b"
        b_close_cursor = cursor
        self.close_product_safely()
        observed, cursor = self.operation_requests_since(b_close_cursor)
        self.assertEqual(observed, b_close, "B close provider request sequence mismatch")
        self.finish_current_event_stream()
        self.assertTrue(b_context["home"] != main_context["home"]
                        and b_context["tmp"] != main_context["tmp"]
                        and b_context["xdg"] != main_context["xdg"],
                        "B did not use fresh HOME, XDG, and TMPDIR")

        self.provider.phase = "final"
        self.provider.accepted_access_token = None
        c_optional_start = len(self.provider.optional_gets)
        cursor = len(self.provider.operation_requests)
        c_context = self.start_public_process("C", environment="C")
        c_integration = self.wait_discovery()[1]
        self.assertEqual(c_integration.get("id", c_integration.get("integrationID")), integration_id,
                         "C integration ID changed")
        self.wait_public_state(integration_id, {
            "phase": "final", "status": cases["C"]["status"], "connections": "empty",
        }, initial_connections, connection_id)
        self.assert_empty_connections(self.integration_record(integration_id), "C integration list")
        c_detail = self.integration_detail(integration_id)
        self.assert_empty_connections(c_detail, "C integration detail")
        self.assertEqual(c_context["root"], main_context["root"])
        self.assertEqual(c_context["db"], main_context["db"])
        self.assertEqual(c_context["config"], main_context["config"])
        observed, cursor = self.operation_requests_since(cursor)
        self.assertEqual(observed, cases["C"]["requests"], "C startup provider requests mismatch")
        self.assertTrue(all(item.get("status") == 405
                            for item in self.provider.optional_gets[c_optional_start:]),
                        "C optional MCP GET did not return 405")
        self.assertTrue(c_context["home"] != main_context["home"]
                        and c_context["tmp"] != main_context["tmp"]
                        and c_context["xdg"] != main_context["xdg"]
                        and c_context["home"] != b_context["home"]
                        and c_context["tmp"] != b_context["tmp"]
                        and c_context["xdg"] != b_context["xdg"],
                        "C did not use fresh HOME, XDG, and TMPDIR")
        self.provider.phase = "close-c"
        c_close = cases["C"]["close"]
        self.close_current_product(c_close, cursor)
        self.check_all_secrets_absent([
            (logout_path, LOGOUT_CASES_SHA256), (refresh_path, REFRESH_CASES_SHA256),
        ])
        self.assertTrue(all(request.get("status") == 405
                            for request in self.provider.all_requests
                            if request.get("method") == "GET" and request.get("path") == "/mcp"),
                        "optional MCP GET did not return 405")
        self.assertEqual(self.closed_profiles, ["A", "control", "B", "C"],
                         "not all four product launches closed normally")
        self.assert_static_inputs_unchanged()

    def credential_fields_from(self, connections):
        self.assertEqual(len(connections), 1, "initial credential connection was missing")
        connection = connections[0]
        return {"id": connection.get("id"), "label": connection.get("label"),
                "method": connection.get("method")}


if __name__ == "__main__":
    unittest.main()
