"""Public MCP OAuth refusal behavior and retained connection checks."""

import hashlib
import http.server
import errno
import json
import os
import socket
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_mcp_auth
import test_mcp_reconnect
import test_mcp_refresh


CASES_SHA256 = "de1dcb37d850f365eb2bf23d8ee28ed6e9a5b4a7d412e5b77bdfd7c4a41c28c3"
TOOL_NAME = "echo_echo"
MCP_TOOL_NAME = "echo"


class RefusalHandler(test_mcp_refresh.RefreshHandler):
    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/authorize" and self.server.refusal_description is not None:
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            redirect_uri = query.get("redirect_uri", [""])[0]
            state = query.get("state", [""])[0]
            callback = urllib.parse.urlsplit(redirect_uri)
            callback_query = urllib.parse.parse_qsl(callback.query, keep_blank_values=True)
            callback_query.extend([
                ("state", state),
                ("error", "access_denied"),
                ("error_description", self.server.refusal_description),
            ])
            location = urllib.parse.urlunsplit((
                callback.scheme, callback.netloc, callback.path,
                urllib.parse.urlencode(callback_query), callback.fragment,
            ))
            self.server.safe_requests.append({"method": "GET", "path": path, "status": 302})
            self.server.last_refusal_state = state
            self.server.last_authorize_had_authorization = self.headers.get("Authorization") is not None
            self.server.refusal_description = None
            self.send_response(302)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            return
        if path == "/metadata":
            super().do_GET()
            self.server.safe_requests.append({"method": "GET", "path": path, "status": 200})
            return
        super().do_GET()

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/token":
            self.server.safe_requests.append({"method": "POST", "path": path, "status": 200})
        super().do_POST()

    def do_DELETE(self):
        path = urllib.parse.urlsplit(self.path).path
        session_id = self.headers.get("Mcp-Session-Id", "")
        access = self.bearer()
        authorized = bool(access and self.server.accepted_access_token
                          and access == self.server.accepted_access_token)
        valid_session = session_id == self.server.current_session_id
        status = 200 if authorized and valid_session else 401
        self.record({"method": "DELETE", "path": path, "status": status,
                     "session": self.server.session_labels.get(session_id, "absent")})
        self.server.safe_requests.append({
            "method": "DELETE", "path": path, "status": status,
            "session": self.server.session_labels.get(session_id, "absent"),
        })
        if status == 200:
            self.server.current_session_id = None
            self.server.current_session_owner = None
        self.send_empty(status)

    def mcp_request(self, body):
        try:
            request = json.loads(body) if body else {}
        except json.JSONDecodeError:
            request = {}
        method = request.get("method")
        params = request.get("params") if isinstance(request.get("params"), dict) else {}
        session_id = self.headers.get("Mcp-Session-Id")
        access = self.bearer()
        authorized = bool(access and self.server.accepted_access_token
                          and access == self.server.accepted_access_token)
        session = (session_id is not None if method == "initialize"
                   else session_id == self.server.current_session_id
                   and self.server.current_session_id is not None
                   and self.server.current_session_owner == access)
        status = (401 if not authorized else 202 if method == "notifications/initialized"
                  else 200 if method == "initialize" or session else 404)
        with self.server.lock:
            self.server.mcp_observations.append({
                "method": method,
                "status": status,
                "phase": self.server.phase,
                "bearer_a": access == self.server.tokens["A"],
                "session": session,
            })
        if not authorized:
            observation = {"method": "POST", "path": "/mcp", "status": 401,
                           "absent": session_id is None and self.headers.get("Authorization") is None,
                           "rpc": method, "session": "absent" if session_id is None else "unknown"}
            self.server.safe_requests.append(observation)
            self.record(observation)
            self.send_response(401)
            self.send_header("WWW-Authenticate", "Bearer")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if method == "initialize":
            label = "S" + str(len(self.server.issued_session_ids) + 1)
            session_id = label
            self.server.session_labels[session_id] = label
            self.server.issued_session_ids.append(session_id)
            self.server.current_session_id = session_id
            self.server.current_session_owner = access
            self.record({"method": "POST", "path": "/mcp", "status": 200,
                         "session": "absent", "issued": label, "rpc": method})
            self.server.safe_requests.append({"method": "POST", "path": "/mcp", "status": 200,
                                              "session": "absent", "issued": label, "rpc": method})
            self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"), "result": {
                "protocolVersion": params.get("protocolVersion", "2025-11-25"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "echo", "version": "1.0.0"},
            }}, headers={"Mcp-Session-Id": session_id})
            return
        label = self.server.session_labels.get(session_id, "unknown")
        if method == "notifications/initialized":
            observation = {"method": "POST", "path": "/mcp", "status": 202,
                           "session": label, "rpc": method}
            self.server.safe_requests.append(observation)
            self.record(observation)
            self.send_empty(202)
            return
        if method == "tools/list":
            observation = {"method": "POST", "path": "/mcp", "status": 200,
                           "session": label, "rpc": method}
            self.server.safe_requests.append(observation)
            self.record(observation)
            self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"), "result": {
                "tools": [{
                    "name": MCP_TOOL_NAME,
                    "description": "Echo the supplied message.",
                    "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}},
                                    "required": ["message"]},
                }],
            }}, headers={"Mcp-Session-Id": session_id})
            return
        if method != "tools/call":
            self.send_json(404, {"jsonrpc": "2.0", "id": request.get("id"),
                                 "error": {"code": -32601, "message": "Method not found"}})
            return
        arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        message = arguments.get("message")
        metadata = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
        valid = (session_id == self.server.current_session_id
                 and self.server.current_session_owner == access)
        observation = {"method": "POST", "path": "/mcp", "status": 200 if valid else 404,
                       "session": label, "name": params.get("name"), "arguments": arguments,
                       "message": message, "executed": valid, "rpc": method,
                       "metadata_session": metadata.get("ai.opencode/sessionID"),
                       "progress_token": metadata.get("progressToken"),
                       "request_id": request.get("id"),
                       "progress_matches": (request.get("id") is not None
                                            and metadata.get("progressToken") is not None
                                            and type(metadata.get("progressToken")) is type(request.get("id"))
                                            and metadata.get("progressToken") == request.get("id")),
                       "bearer_a": access == self.server.tokens["A"]}
        self.server.safe_requests.append(observation)
        self.server.call_observations.append(observation)
        if valid:
            self.server.executions.append(message)
        self.record(observation)
        if not valid:
            self.send_json(404, {"jsonrpc": "2.0", "id": request.get("id"),
                                 "error": {"code": -32001, "message": "MCP session not found"}})
            return
        self.send_json(200, {"jsonrpc": "2.0", "id": request.get("id"), "result": {
            "content": [{"type": "text", "text": "Echo: " + str(message)}],
        }}, headers={"Mcp-Session-Id": session_id})


class RefusalProvider(test_mcp_refresh.RefreshProvider):
    def __init__(self):
        super().__init__()
        self.RequestHandlerClass = RefusalHandler
        self.refusal_description = None
        self.last_refusal_state = None
        self.last_authorize_had_authorization = None
        self.safe_requests = []
        self.issued_session_ids = []
        self.session_labels = {}
        self.current_session_id = None
        self.current_session_owner = None
        self.executions = []
        self.call_observations = []
        self.mcp_observations = []
        self.tools_list_gate = None
        self.phase = "oauth"


class McpRefusalTests(unittest.TestCase):
    required_path = test_mcp_auth.McpAuthTests.required_path
    api_request = test_mcp_auth.McpAuthTests.api_request
    location_query = test_mcp_auth.McpAuthTests.location_query
    integration_data = test_mcp_auth.McpAuthTests.integration_data
    wait_discovery = test_mcp_auth.McpAuthTests.wait_discovery
    bridge_profiles = test_mcp_auth.McpAuthTests.bridge_profiles
    capture_bridge_profiles = test_mcp_auth.McpAuthTests.capture_bridge_profiles
    wait_bridge_profiles_removed = test_mcp_auth.McpAuthTests.wait_bridge_profiles_removed

    oauth_login = test_mcp_refresh.McpRefreshTests.oauth_login
    start_event_stream = test_mcp_reconnect.McpReconnectTests.start_event_stream
    read_event_stream = test_mcp_refresh.McpRefreshTests.read_event_stream
    finish_event_stream = test_mcp_refresh.McpRefreshTests.finish_event_stream
    close_product_safely = test_mcp_refresh.McpRefreshTests.close_product_safely

    start_product = test_mcp_reconnect.McpReconnectTests.start_product
    model_base_url = test_mcp_reconnect.McpReconnectTests.model_base_url
    create_session_and_prompt = test_mcp_reconnect.McpReconnectTests.create_session_and_prompt
    wait_model_arrival = test_mcp_reconnect.McpReconnectTests.wait_model_arrival
    wait_model_stage = test_mcp_reconnect.McpReconnectTests.wait_model_stage
    model_requests_for = test_mcp_reconnect.McpReconnectTests.model_requests_for
    assert_model_pair = test_mcp_reconnect.McpReconnectTests.assert_model_pair
    assert_model_continuation = test_mcp_reconnect.McpReconnectTests.assert_model_continuation
    read_history = test_mcp_reconnect.McpReconnectTests.read_history
    wait_active = test_mcp_reconnect.McpReconnectTests.wait_active
    read_history_without_wait = test_mcp_reconnect.McpReconnectTests.read_history_without_wait
    assert_connected_credential = test_mcp_reconnect.McpReconnectTests.assert_connected_credential
    assert_history_case = test_mcp_reconnect.McpReconnectTests.assert_history_case
    connection_from_oauth = test_mcp_reconnect.McpReconnectTests.connection_from_oauth
    snapshot_root = test_mcp_reconnect.McpReconnectTests.snapshot_root

    def setUp(self):
        test_mcp_reconnect.McpReconnectTests.setUp(self)
        previous = self.provider
        previous.shutdown()
        previous.server_close()
        self.provider_thread.join(timeout=3)
        self.provider = RefusalProvider()
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.permission_effect = "allow"

    def tearDown(self):
        test_mcp_reconnect.McpReconnectTests.tearDown(self)

    def load_cases(self):
        value = os.environ.get("OPENCODE_TEST_MCP_REFUSAL_CASES")
        self.assertTrue(value and Path(value).is_absolute(),
                        "absolute OPENCODE_TEST_MCP_REFUSAL_CASES is required")
        path = Path(value)
        self.assertTrue(path.is_file(), "MCP refusal cases file is missing")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), CASES_SHA256,
                         "MCP refusal cases SHA-256 mismatch")
        self.cases_path = path
        return path, json.loads(raw)

    def get_attempt(self, integration_id, attempt_id):
        path = "/api/integration/" + urllib.parse.quote(integration_id, safe="") \
            + "/connect/oauth/" + urllib.parse.quote(attempt_id, safe="") \
            + "?" + self.location_query()
        status, response = self.api_request("GET", path, timeout=10)
        self.assertEqual(status, 200, "public OAuth attempt read failed")
        self.assert_location(response)
        data = self.integration_data(response)
        self.assertIsInstance(data, dict)
        return data

    def integration_method(self, integration_id=None):
        status, response = self.api_request("GET", "/api/integration?" + self.location_query(), timeout=10)
        self.assertEqual(status, 200, "public integration list failed")
        self.assert_location(response)
        records = self.integration_data(response)
        self.assertIsInstance(records, list)
        matches = [record for record in records if isinstance(record, dict)
                   and record.get("name") == "echo"
                   and (integration_id is None or record.get("id") == integration_id)]
        self.assertEqual(len(matches), 1, "echo integration was not unique")
        record = matches[0]
        integration_id = record.get("id")
        self.assertTrue(isinstance(integration_id, str) and integration_id,
                        "echo integration ID is missing")
        status, detail_response = self.api_request(
            "GET", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "?" + self.location_query(), timeout=10)
        self.assertEqual(status, 200, "public integration detail failed")
        self.assert_location(detail_response)
        detail = self.integration_data(detail_response)
        self.assertIsInstance(detail, dict)
        methods = [method for method in detail.get("methods", [])
                   if isinstance(method, dict) and method.get("type") == "oauth"]
        list_methods = [method for method in record.get("methods", [])
                        if isinstance(method, dict) and method.get("type") == "oauth"]
        self.assertEqual(len(methods), 1, "OAuth method was not unique in integration detail")
        self.assertEqual(len(list_methods), 1, "OAuth method was not unique in integration list")
        self.assertEqual(methods[0].get("id"), list_methods[0].get("id"),
                         "OAuth method changed between list and detail")
        return integration_id, methods[0]["id"], records, record, detail

    def assert_mcp_status(self, expected_status):
        status, response = self.api_request("GET", "/api/mcp?" + self.location_query(), timeout=10)
        self.assertEqual(status, 200, "public MCP status request failed")
        self.assert_location(response)
        entries = self.integration_data(response)
        matches = [entry for entry in entries if isinstance(entry, dict) and entry.get("name") == "echo"]
        self.assertEqual(len(matches), 1, "echo MCP status was not unique")
        self.assertEqual(matches[0].get("status"), expected_status)
        return matches[0]

    def assert_refusal_connections(self, integration_id, expected_connections):
        list_status, response = self.api_request("GET", "/api/integration?" + self.location_query(), timeout=10)
        self.assertEqual(list_status, 200, "public integration list after refusal failed")
        self.assert_location(response)
        matches = [record for record in self.integration_data(response)
                   if isinstance(record, dict) and record.get("id") == integration_id]
        self.assertEqual(len(matches), 1, "integration disappeared after refusal")
        self.assertEqual(matches[0].get("connections"), expected_connections)
        detail_status, detail_response = self.api_request(
            "GET", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "?" + self.location_query(), timeout=10)
        self.assertEqual(detail_status, 200, "public integration detail after refusal failed")
        self.assert_location(detail_response)
        detail = self.integration_data(detail_response)
        self.assertEqual(detail.get("connections"), expected_connections)

    def assert_location(self, response):
        self.assertEqual(response.get("location"), {"directory": str(self.project)})

    def assert_attempt_start_location(self, attempt_path):
        attempt_id = urllib.parse.unquote(urllib.parse.urlsplit(attempt_path).path.rsplit("/", 1)[-1])
        for raw in reversed(self.api_bodies):
            try:
                response = json.loads(raw)
            except json.JSONDecodeError:
                continue
            data = response.get("data") if isinstance(response, dict) else None
            if isinstance(data, dict) and data.get("attemptID") == attempt_id:
                self.assert_location(response)
                return
        self.fail("successful OAuth connect response was not captured")

    def assert_integration_identity(self, integration_id, method_id):
        observed_id, observed_method, _records, _record, _detail = self.integration_method(integration_id)
        self.assertTrue(observed_id == integration_id, "integration ID changed after refusal")
        self.assertTrue(observed_method == method_id, "OAuth method ID changed after refusal")

    def assert_refusal_attempt(self, integration_id, method_id, profile, label, description):
        attempt_id, authorization_url, state, attempt_time = self.start_refusal_attempt(
            integration_id, method_id, label)
        callback_body, callback_status, callback_type = self.refuse_authorization(
            authorization_url, description)
        self.assertTrue(self.provider.last_refusal_state == state,
                        "provider refusal changed OAuth state")
        self.assertEqual(callback_status, profile["callback"]["status"])
        self.assertEqual(callback_type, profile["callback"]["type"])
        description_in_html = profile["callback"].get("description_in_html", True)
        self.assertTrue((description.encode() in callback_body) is description_in_html,
                        "callback HTML refusal description handling did not match profile")
        failed = self.wait_failed_attempt(integration_id, attempt_id, attempt_time,
                                          profile["terminal"]["message"])
        self.assertEqual(failed.get("status"), profile["terminal"]["status"])
        self.assertEqual(attempt_time["expires"] - attempt_time["created"],
                         profile["duration_ms"])
        safe_text = profile["callback"].get("safe_text_in_html")
        if safe_text:
            self.assertTrue(safe_text.encode() in callback_body,
                            "callback HTML omitted its safe refusal message")
        callback = urllib.parse.urlsplit(urllib.parse.parse_qs(
            urllib.parse.urlsplit(authorization_url).query)["redirect_uri"][0])
        self.assertTrue(callback.hostname and callback.port,
                        "OAuth callback listener address was missing")
        self.wait_callback_listener_closed(callback.hostname, callback.port)
        return attempt_id, attempt_time, callback_body

    def assert_profile_requests(self, start, profile):
        observed = self.provider.safe_requests[start:]
        self.assertEqual(observed, profile["requests"],
                         "OAuth refusal provider request order did not match public profile")
        self.assertFalse(any(request.get("path") == "/token" for request in observed),
                         "OAuth refusal exchanged a token")

    def assert_previous_attempt_complete(self, attempt_path, attempt_time):
        status, response = self.api_request("GET", attempt_path, timeout=10)
        self.assertEqual(status, 200, "previous OAuth attempt read failed")
        self.assert_location(response)
        data = self.integration_data(response)
        self.assertEqual(data.get("status"), "complete")
        self.assertEqual(data.get("time"), attempt_time)

    def run_retained_echo(self, retained, integration_id, connection):
        case = {
            "prompt": "Check " + retained["message"],
            "message": retained["message"],
            "name": retained["name"],
            "call_id": retained["call_id"],
            "result": retained["result"],
            "finish": retained["finish"],
        }
        self.model.cases_by_prompt[case["prompt"]] = case
        session_id = "mcp-refusal-retained-session"
        item_id = "mcp-refusal-retained-item"
        deadline = time.monotonic() + 35
        self.create_session_and_prompt(session_id, "Retained MCP echo", item_id,
                                        case["prompt"], deadline)
        initial = self.wait_model_stage(case, "call", deadline)
        continuation = self.wait_model_stage(case, "continue", deadline)
        pair = self.assert_model_pair(case)
        self.assertIs(pair[0], initial)
        self.assertIs(pair[1], continuation)
        self.assert_model_continuation(continuation, case)
        history = self.read_history(session_id, deadline)
        self.assert_history_case(history, case)
        user_messages = [message for message in history if isinstance(message, dict)
                         and message.get("type") == "user" and message.get("id") == item_id]
        self.assertEqual(len(user_messages), 1)
        self.assertEqual(user_messages[0].get("text"), case["prompt"])
        user_index = history.index(user_messages[0])
        tool_indices = [index for index, message in enumerate(history)
                        if isinstance(message, dict) and message.get("type") == "assistant"
                        and message.get("finish") == "tool-calls"
                        and any(block.get("id") == case["call_id"]
                                for block in message.get("content", []) if isinstance(block, dict))]
        final_indices = [index for index, message in enumerate(history)
                         if isinstance(message, dict) and message.get("type") == "assistant"
                         and message.get("finish") == "stop"
                         and any(block.get("type") == "text" and block.get("text") == case["finish"]
                                 for block in message.get("content", []) if isinstance(block, dict))]
        idle_indices = [index for index, message in enumerate(history)
                        if isinstance(message, dict) and message.get("type") == "idle"
                        and message.get("outcome") == retained["outcome"]]
        self.assertEqual(len(tool_indices), 1)
        self.assertEqual(len(final_indices), 1)
        self.assertTrue(any(user_index < tool_index < final_indices[0] < idle_index
                            for tool_index in tool_indices for idle_index in idle_indices),
                        "retained V2 history omitted the ordered terminal success")
        self.assertEqual(self.provider.executions, [case["message"]],
                         "retained MCP echo did not execute exactly once")
        self.assertEqual(len(self.provider.call_observations), 1,
                         "retained MCP echo did not issue exactly one tools/call")
        call = self.provider.call_observations[0]
        self.assertEqual(call.get("session"), "S1")
        self.assertEqual(call.get("name"), MCP_TOOL_NAME)
        self.assertEqual(call.get("arguments"), {"message": case["message"]})
        self.assertEqual(call.get("metadata_session"), session_id)
        self.assertTrue(call.get("progress_matches"))
        self.assertTrue(call.get("bearer_a"))
        self.assertTrue(call.get("executed"))
        self.assert_connected_credential(integration_id, connection)

    def finish_profile(self, cases_path):
        self.close_product_safely()
        self.assertIsNone(self.provider.current_session_id,
                          "active MCP session remained after normal close")
        self.finish_event_stream()
        self.sse_response.close()
        self.check_secrets_and_inputs(cases_path, {
            self.config_path: self.input_config_bytes,
            self.policy_path: self.input_policy_bytes,
            self.permissions_path: self.input_permissions_bytes,
        })

    def assert_inputs_unchanged(self, cases_path, inputs=None):
        if inputs is None:
            inputs = {
                self.config_path: self.input_config_bytes,
                self.policy_path: self.input_policy_bytes,
                self.permissions_path: self.input_permissions_bytes,
            }
        for path, snapshot in inputs.items():
            self.assertTrue(path.is_file() and path.read_bytes() == snapshot,
                            "refusal input changed")
        self.assertTrue(self.project_path.is_dir()
                        and self.snapshot_root(self.project_path) == self.input_root_snapshot,
                        "refusal source ROOT changed")
        self.assertTrue(self.instructions_path.is_dir()
                        and not list(self.instructions_path.iterdir()),
                        "refusal instruction-config changed")
        self.assertEqual(hashlib.sha256(cases_path.read_bytes()).hexdigest(), CASES_SHA256,
                         "public refusal cases input changed")

    def check_secrets_and_inputs(self, cases_path, inputs):
        secret_values = [test_mcp_auth.AUTHORIZATION_CODE.encode(),
                         *(value.encode() for value in self.provider.tokens.values()),
                         self.token.encode()]
        outputs = b"\n".join(self.api_bodies)
        outputs += b"".join(capture.bytes() for capture in self.output_captures)
        outputs += bytes(self.sse_raw)
        outputs += json.dumps({"requests": self.provider.all_requests,
                               "safe_requests": self.provider.safe_requests,
                               "oauth_checks": self.provider.oauth_checks},
                              separators=(",", ":")).encode()
        outputs += json.dumps([record.get("body") for record in self.model.requests],
                              separators=(",", ":")).encode()
        for value in secret_values:
            self.assertFalse(value in outputs, "secret appeared in refusal output")
        self.assert_inputs_unchanged(cases_path, inputs)

    def test_empty_profile_refuses_first_oauth_attempt(self):
        cases_path, cases = self.load_cases()
        profile = cases["profiles"]["empty"]
        self.start_product("refusal-empty")
        self.start_event_stream()
        self.wait_discovery()
        integration_id, method_id, _records, _record, _detail = self.integration_method()
        request_cursor = len(self.provider.safe_requests)
        self.provider.refusal_description = profile["callback"]["description"][0]
        self.assert_refusal_attempt(integration_id, method_id, profile, "Refused account",
                                   profile["callback"]["description"][0])
        self.assert_profile_requests(request_cursor, profile)
        self.assert_mcp_status(profile["status"])
        self.assert_refusal_connections(integration_id, [])
        self.assert_integration_identity(integration_id, method_id)
        self.assertEqual(self.provider.issued_session_ids, [],
                         "refused empty profile established an MCP session")
        self.finish_profile(cases_path)

    def test_active_connection_survives_oauth_refusal_and_retained_echo(self):
        cases_path, cases = self.load_cases()
        profile = cases["profiles"]["active"]
        self.provider.phase = "oauth"
        integration_id, previous_attempt_path, previous_time, connections, connection_id = self.oauth_login(
            "refusal-active")
        self.assert_attempt_start_location(previous_attempt_path)
        connection = self.connection_from_oauth(integration_id, connections)
        self.assertEqual(connection_id, connection["id"])
        self.assertEqual(len(connections), profile["connections"])
        self.assert_connected_credential(integration_id, connection)
        self.assert_mcp_status(profile["status"])
        method_integration, method_id, _records, _record, _detail = self.integration_method(integration_id)
        self.assertEqual(method_integration, integration_id)
        request_cursor = len(self.provider.safe_requests)
        self.provider.phase = "oauth"
        self.provider.refusal_description = profile["callback"]["description"][0]
        self.assert_refusal_attempt(integration_id, method_id, profile, "Refused account",
                                   profile["callback"]["description"][0])
        self.assert_profile_requests(request_cursor, profile)
        self.assert_previous_attempt_complete(previous_attempt_path, previous_time)
        self.assert_refusal_connections(integration_id, connections)
        self.assert_integration_identity(integration_id, method_id)
        self.assert_mcp_status(profile["status"])
        self.assertTrue(self.provider.issued_session_ids == ["S1"],
                        "refused relogin changed the active MCP session")
        self.run_retained_echo(cases["retained"], integration_id, connection)
        retained_requests = self.provider.safe_requests[request_cursor + len(profile["requests"]):]
        self.assertFalse(any(request.get("path") in ("/token", "/authorize")
                             for request in retained_requests),
                         "retained echo started another OAuth exchange")
        self.finish_profile(cases_path)

    def test_access_token_in_refusal_description_is_redacted(self):
        cases_path, cases = self.load_cases()
        profile = cases["profiles"]["active"]
        self.provider.phase = "oauth"
        integration_id, _previous_attempt_path, _previous_time, connections, connection_id = self.oauth_login(
            "refusal-sensitive")
        self.assert_attempt_start_location(_previous_attempt_path)
        connection = self.connection_from_oauth(integration_id, connections)
        self.assertEqual(connection_id, connection["id"])
        self.assertEqual(len(connections), profile["connections"])
        self.assert_connected_credential(integration_id, connection)
        self.assert_mcp_status(profile["status"])
        method_integration, method_id, _records, _record, _detail = self.integration_method(integration_id)
        self.assertEqual(method_integration, integration_id)
        access_token = self.provider.tokens["A"]
        unsafe_description = "Bearer " + access_token
        secure_profile = {
            "callback": {"status": 400, "type": "text/html", "description_in_html": False,
                         "safe_text_in_html": "Authorization failed"},
            "terminal": {"status": "failed", "message": "Authorization failed"},
            "duration_ms": 600000,
        }
        request_cursor = len(self.provider.safe_requests)
        self.provider.phase = "oauth"
        self.provider.refusal_description = unsafe_description
        _attempt_id, _attempt_time, callback_body = self.assert_refusal_attempt(
            integration_id, method_id, secure_profile, "Refused account", unsafe_description)
        self.assertFalse(unsafe_description.encode() in callback_body,
                         "dangerous refusal text appeared in callback HTML")
        self.assertFalse(access_token.encode() in callback_body,
                         "access token appeared in callback HTML")
        self.assert_profile_requests(request_cursor, profile)
        self.assert_refusal_connections(integration_id, connections)
        self.assert_integration_identity(integration_id, method_id)
        self.assert_mcp_status(profile["status"])
        self.run_retained_echo(cases["retained"], integration_id, connection)
        retained_requests = self.provider.safe_requests[request_cursor + len(profile["requests"]):]
        self.assertFalse(any(request.get("path") in ("/token", "/authorize")
                             for request in retained_requests),
                         "retained echo started another OAuth exchange")
        self.finish_profile(cases_path)

    def start_refusal_attempt(self, integration_id, method_id, label):
        status, response = self.api_request(
            "POST", "/api/integration/" + urllib.parse.quote(integration_id, safe="")
            + "/connect/oauth?" + self.location_query(),
            {"methodID": method_id, "label": label}, timeout=10)
        self.assertEqual(status, 200, "public OAuth refusal attempt did not start")
        self.assert_location(response)
        data = self.integration_data(response)
        self.assertIsInstance(data, dict)
        self.assertEqual(data.get("instructions"),
                         "Authorize echo in your browser. This window will close automatically.")
        self.assertEqual(data.get("mode"), "auto")
        self.assertIs(data.get("paste"), True)
        attempt_time = data.get("time")
        self.assertIsInstance(attempt_time, dict)
        self.assertIsInstance(attempt_time.get("created"), int)
        self.assertIsInstance(attempt_time.get("expires"), int)
        self.assertEqual(attempt_time.get("expires") - attempt_time.get("created"), 600000)
        attempt_id = data.get("attemptID")
        authorization_url = data.get("url")
        self.assertTrue(isinstance(attempt_id, str) and attempt_id,
                        "OAuth attempt ID is missing")
        self.assertTrue(isinstance(authorization_url, str) and authorization_url,
                        "local authorization URL is missing")
        parsed = urllib.parse.urlsplit(authorization_url)
        self.assertEqual(parsed.scheme, "http")
        self.assertEqual(parsed.hostname, "127.0.0.1")
        self.assertEqual(parsed.path, "/authorize")
        query = urllib.parse.parse_qs(parsed.query)
        state = query.get("state", [""])[0]
        redirect_uri = query.get("redirect_uri", [""])[0]
        self.assertTrue(state, "authorization URL omitted OAuth state")
        callback = urllib.parse.urlsplit(redirect_uri)
        self.assertEqual(callback.scheme, "http")
        self.assertEqual(callback.hostname, urllib.parse.urlsplit(self.http_base).hostname)
        self.assertEqual(callback.path, "/callback")
        initial_attempt = self.get_attempt(integration_id, attempt_id)
        self.assertEqual(initial_attempt.get("status"), "pending")
        self.assertEqual(initial_attempt.get("time"), attempt_time)
        return attempt_id, authorization_url, state, attempt_time

    def refuse_authorization(self, authorization_url, expected_description):
        opener = urllib.request.build_opener(test_mcp_auth.NoRedirectHandler())
        try:
            with opener.open(authorization_url, timeout=10) as response:
                authorize_status = response.status
                authorize_headers = response.headers
        except urllib.error.HTTPError as error:
            authorize_status = error.code
            authorize_headers = error.headers
            error.close()
        except (urllib.error.URLError, ValueError):
            self.fail("provider authorization request failed")
        self.assertEqual(authorize_status, 302, "provider authorization did not redirect")
        location = authorize_headers.get("Location")
        self.assertTrue(isinstance(location, str) and location,
                        "provider refusal redirect was missing")
        callback_url = urllib.parse.urlsplit(location)
        callback_query = urllib.parse.parse_qs(callback_url.query)
        authorization_query = urllib.parse.parse_qs(urllib.parse.urlsplit(authorization_url).query)
        state = authorization_query.get("state", [""])[0]
        self.assertTrue(callback_query.get("state") == [state], "callback changed OAuth state")
        self.assertEqual(callback_query.get("error"), ["access_denied"])
        self.assertTrue(callback_query.get("error_description") == [expected_description],
                        "callback description did not match the requested refusal")
        self.assertNotIn("code", callback_query, "refusal callback included an authorization code")
        self.assertFalse(self.provider.last_authorize_had_authorization,
                         "provider authorization request carried product Basic credentials")
        request = urllib.request.Request(location, headers={"Accept": "text/html"}, method="GET")
        self.assertFalse(any(name.lower() == "authorization" for name, _ in request.header_items()),
                         "callback request carried product Basic credentials")
        try:
            with opener.open(request, timeout=10) as response:
                callback_status = response.status
                callback_headers = response.headers
                callback_body = response.read()
        except urllib.error.HTTPError as error:
            callback_status = error.code
            callback_headers = error.headers
            callback_body = error.read()
            error.close()
        except (urllib.error.URLError, ValueError):
            self.fail("public OAuth callback request failed")
        self.api_bodies.append(callback_body)
        self.assertEqual(callback_status, 400, "public OAuth callback did not reject refusal")
        self.assertEqual(callback_headers.get_content_type(), "text/html")
        return callback_body, callback_status, callback_headers.get_content_type()

    def wait_failed_attempt(self, integration_id, attempt_id, attempt_time, message):
        path = "/api/integration/" + urllib.parse.quote(integration_id, safe="") \
            + "/connect/oauth/" + urllib.parse.quote(attempt_id, safe="") \
            + "?" + self.location_query()
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            status, response = self.api_request("GET", path, timeout=min(10, deadline - time.monotonic()))
            self.assertEqual(status, 200, "public OAuth attempt polling failed")
            self.assert_location(response)
            data = self.integration_data(response)
            if data.get("status") == "failed":
                self.assertTrue(data.get("message") == message,
                                "OAuth attempt failure message did not match")
                self.assertEqual(data.get("time"), attempt_time)
                repeated = self.get_attempt(integration_id, attempt_id)
                self.assertEqual(repeated.get("status"), "failed")
                self.assertTrue(repeated.get("message") == message,
                                "repeated OAuth attempt failure message changed")
                self.assertEqual(repeated.get("time"), attempt_time)
                return data
            time.sleep(0.03)
        self.fail("OAuth refusal attempt did not reach failed status")

    def wait_callback_listener_closed(self, host, port):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                connection = socket.create_connection(
                    (host, port), timeout=min(1, deadline - time.monotonic()))
                connection.close()
            except OSError as error:
                if error.errno == errno.ECONNREFUSED:
                    return
            time.sleep(0.03)
        self.fail("OAuth callback listener did not refuse a new TCP connection")
