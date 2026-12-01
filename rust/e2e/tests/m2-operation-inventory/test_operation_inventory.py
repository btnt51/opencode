"""Public smoke coverage for the M2 operation inventory candidate."""

import hashlib
import http.client
import json
import os
from pathlib import Path
import select
import shlex
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


ROOT = Path(__file__).resolve().parents[4]
EXPECTED_OPS = {
    "close",
    "session.create",
    "session.prompt",
    "session.resume",
    "session.history",
    "session.interrupt",
    "session.enqueue",
    "session.steer",
    "session.drain",
    "session.inbox.list",
    "session.inbox.cancel",
    "session.inbox.update",
    "session.wake",
    "session.awaitIdle",
    "session.execution.active",
    "session.execution.isActive",
    "form.list",
    "session.form.list",
    "session.form.create",
    "session.form.get",
    "session.form.reply",
    "session.form.cancel",
    "permission.saved.list",
    "permission.saved.remove",
    "permission.request.list",
    "session.permission.list",
    "session.permission.create",
    "session.permission.get",
    "session.permission.reply",
    "session.instructions.entry.list",
    "session.instructions.entry.put",
    "session.instructions.entry.remove",
}
COMMAND_FIELDS = {
    "op",
    "inputs",
    "result",
    "errors",
    "activation",
    "durability",
    "execution",
    "contracts",
    "scope",
}
COMMIT = "08a7d2a6f9ec54c768b4af60fd7c02c3b2e060a7"
BINARY_SHA = "d8ad6e526ad2497f31fcfd00dab6090abe4993d9e7081f69563628d3d3226c18"
EXPECTED_INPUT_FIELDS = {
    "close": set(),
    "session.create": {"sessionID", "permissions", "plugins"},
    "session.prompt": {"sessionID", "itemID", "text", "resume"},
    "session.resume": {"sessionID"},
    "session.history": {"sessionID"},
    "session.interrupt": {"sessionID", "resume", "awaitSettlement"},
    "session.enqueue": {"sessionID", "itemID", "text"},
    "session.steer": {"sessionID", "itemID", "text"},
    "session.drain": {"sessionID", "maxItems"},
    "session.inbox.list": {"sessionID"},
    "session.inbox.cancel": {"sessionID", "itemID"},
    "session.inbox.update": {"sessionID", "itemID", "delivery"},
    "session.wake": {"sessionID", "scope"},
    "session.awaitIdle": {"sessionID"},
    "session.execution.active": set(),
    "session.execution.isActive": {"sessionID"},
    "form.list": set(),
    "session.form.list": {"sessionID"},
    "session.form.create": {"sessionID", "title", "fields", "metadata", "formID"},
    "session.form.get": {"sessionID", "formID"},
    "session.form.reply": {"sessionID", "formID", "answer"},
    "session.form.cancel": {"sessionID", "formID"},
    "permission.saved.list": {"projectID"},
    "permission.saved.remove": {"savedID"},
    "permission.request.list": set(),
    "session.permission.list": {"sessionID"},
    "session.permission.create": {"sessionID", "action", "resources", "save", "metadata", "source", "message"},
    "session.permission.get": {"sessionID", "requestID"},
    "session.permission.reply": {"sessionID", "requestID", "decision", "message"},
    "session.instructions.entry.list": {"sessionID"},
    "session.instructions.entry.put": {"sessionID", "key", "value"},
    "session.instructions.entry.remove": {"sessionID", "key"},
}


def assert_public_result(test, actual, expected):
    if isinstance(expected, dict):
        test.assertIsInstance(actual, dict)
        for key, value in expected.items():
            test.assertIn(key, actual)
            assert_public_result(test, actual[key], value)
        return
    if isinstance(expected, list):
        test.assertIsInstance(actual, list)
        test.assertEqual(len(actual), len(expected))
        for actual_item, expected_item in zip(actual, expected):
            assert_public_result(test, actual_item, expected_item)
        return
    test.assertEqual(actual, expected)


def required_env(name):
    value = os.environ.get(name)
    if not value:
        raise AssertionError(f"required test environment variable is missing: {name}")
    return Path(value)


def hash_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ProviderHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        with self.server.count_lock:
            self.server.request_count += 1
        body = (
            b'data: {"choices":[{"index":0,"delta":{"content":"fixture"},'
            b'"finish_reason":null}]}\n\n'
            b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
            b'data: [DONE]\n\n'
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format, *_args):
        return


class LoopbackProvider:
    def __enter__(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), ProviderHandler)
        self.server.request_count = 0
        self.server.count_lock = threading.Lock()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        return self

    def __exit__(self, *_args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    @property
    def requests(self):
        with self.server.count_lock:
            return self.server.request_count


class PublicProfile:
    def __init__(self, temp, provider_url, permission_config=None, tool_policy="none", bun_wrapper=None, effect_root=None):
        self.temp = Path(temp)
        self.project = self.temp / "project"
        self.project.mkdir()
        (self.temp / "home").mkdir()
        (self.temp / "xdg").mkdir()
        self.db = self.temp / "candidate.sqlite"
        self.config = self.temp / "instruction-config"
        self.config.mkdir()
        self.token = "fixture_token_for_m2_operation_inventory_001"
        self.provider_url = provider_url
        self.permission_config = Path(permission_config) if permission_config is not None else None
        self.tool_policy = tool_policy
        self.bun_wrapper = Path(bun_wrapper) if bun_wrapper is not None else None
        self.effect_root = Path(effect_root) if effect_root is not None else None

    def env(self):
        env = os.environ.copy()
        env.pop("OPENROUTER_API_KEY", None)
        env["OPENCODE_TEST_HOME"] = str(self.temp / "home")
        env["XDG_CONFIG_HOME"] = str(self.temp / "xdg")
        env["OPENCODE_RUST_HTTP_TOKEN"] = self.token
        if self.effect_root is not None:
            env["OPENCODE_TEST_EFFECT_ROOT"] = str(self.effect_root)
        return env

    def args(self, mode):
        return [
            str(required_env("OPENCODE_RUST_BIN")),
            mode,
            "--db",
            str(self.db),
            "--directory",
            str(self.project),
            "--base-url",
            self.provider_url,
            "--model",
            "fixture-model",
            "--bun",
            str(self.bun_wrapper or required_env("OPENCODE_BUN")),
            "--host",
            str(required_env("OPENCODE_BRIDGE_HOST")),
            "--timeout-ms",
            "60000",
            "--tool-policy",
            self.tool_policy,
            "--max-steps",
            "4",
            "--step-accounting",
            "logical",
            "--instructions",
            "v2",
            "--instruction-config",
            str(self.config),
            "--restart-recovery",
            "managed",
        ] + ([] if self.permission_config is None else ["--permission-config", str(self.permission_config)])


def read_line(process, timeout=70):
    ready, _, _ = select.select([process.stdout], [], [], timeout)
    if not ready:
        raise AssertionError("candidate did not produce the expected public response in time")
    line = process.stdout.readline()
    if not line:
        raise AssertionError(f"candidate exited before the expected public response (exit={process.poll()})")
    return json.loads(line)


def assert_error(test, reply, code):
    test.assertIsInstance(reply, dict)
    test.assertIs(reply.get("ok"), False)
    test.assertEqual(reply.get("error", {}).get("code"), code)


class JsonlTransport:
    def __init__(self, profile):
        self.profile = profile

    def __enter__(self):
        self.process = subprocess.Popen(
            self.profile.args("agent"),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
            env=self.profile.env(),
        )
        try:
            self.ready = read_line(self.process)
        except Exception:
            self.process.kill()
            self.process.wait(timeout=2)
            self.process.stdin.close()
            self.process.stdout.close()
            raise
        return self

    def __exit__(self, *_args):
        try:
            if self.process.poll() is None:
                try:
                    self.request({"id": "cleanup", "op": "close"})
                    self.process.wait(timeout=10)
                except Exception:
                    self.process.kill()
                    self.process.wait(timeout=2)
        finally:
            self.process.stdin.close()
            self.process.stdout.close()

    def request(self, request):
        self.process.stdin.write((json.dumps(request, separators=(",", ":")) + "\n").encode())
        self.process.stdin.flush()
        while True:
            reply = read_line(self.process, timeout=15)
            if reply.get("id") == request.get("id"):
                return reply


class HttpTransport:
    def __init__(self, profile, startup_timeout=70):
        self.profile = profile
        self.startup_timeout = startup_timeout

    def __enter__(self):
        args = self.profile.args("serve") + ["--port", "0"]
        self.process = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
            env=self.profile.env(),
        )
        try:
            self.ready = read_line(self.process, timeout=self.startup_timeout)
        except Exception:
            self.process.kill()
            self.process.wait(timeout=2)
            self.process.stdout.close()
            raise
        return self

    def __exit__(self, *_args):
        try:
            if self.process.poll() is None:
                try:
                    self.request({"id": "cleanup", "op": "close"}, token=self.profile.token)
                    self.process.wait(timeout=10)
                except Exception:
                    self.process.kill()
                    self.process.wait(timeout=2)
        finally:
            self.process.stdout.close()

    @property
    def url(self):
        return self.ready["url"]

    def request(self, request, token=None, timeout=10):
        from urllib.parse import urlsplit

        parsed = urlsplit(self.url)
        connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=timeout)
        body = json.dumps(request, separators=(",", ":"), ensure_ascii=False).encode()
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        try:
            connection.request("POST", "/experimental/m2/command", body=body, headers=headers)
            response = connection.getresponse()
            raw = response.read()
            return (response.status, response.getheaders(), json.loads(raw) if raw else None)
        finally:
            connection.close()

    def connect_sse(self, token=None):
        from urllib.parse import urlsplit

        parsed = urlsplit(self.url)
        connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=10)
        headers = {} if token is None else {"Authorization": f"Bearer {token}"}
        try:
            connection.request("GET", "/experimental/m2/events", headers=headers)
            response = connection.getresponse()
            lines = []
            while True:
                line = response.readline()
                if not line:
                    break
                lines.append(line.decode("utf-8").rstrip("\r\n"))
                if not line.strip():
                    break
            return connection, response, lines
        except Exception:
            connection.close()
            raise


class InventoryContractTests(unittest.TestCase):
    def test_inventory_and_artifact_identity(self):
        inventory_path = ROOT / "specs" / "rust-m2-operation-inventory.json"
        self.assertTrue(inventory_path.is_file(), "public operation inventory is not ready")
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))

        self.assertEqual(inventory.get("schema_version"), 1)
        self.assertEqual(inventory.get("task_id"), "M2.01.r01")
        for key in ("candidate", "launches", "routes", "commands", "exclusions", "unresolved"):
            self.assertIn(key, inventory)

        candidate = inventory["candidate"]
        self.assertEqual(candidate.get("revision"), COMMIT)
        self.assertEqual(candidate.get("platform"), "Linux ARM64")
        bin_path = required_env("OPENCODE_RUST_BIN")
        bridge_path = required_env("OPENCODE_BRIDGE_HOST")
        self.assertTrue(bin_path.is_file())
        self.assertTrue(bridge_path.is_file())
        self.assertTrue(os.access(bin_path, os.X_OK))
        self.assertEqual((ROOT / candidate["binary"]["path"]).resolve(), bin_path.resolve())
        bin_sha = hash_file(bin_path)
        self.assertEqual(candidate["binary"]["sha256"], BINARY_SHA)
        bridge = next((entry for entry in candidate["bridge_inputs"] if (ROOT / entry["path"]).resolve() == bridge_path.resolve()), None)
        self.assertIsNotNone(bridge, "configured bridge host is absent from candidate bridge inputs")
        bridge_sha = hash_file(bridge_path)
        print(f"M2.01.r01 artifact SHA-256: opencode-rust={bin_sha} bridge={bridge_sha}")
        self.assertEqual(bin_sha, candidate["binary"]["sha256"])
        self.assertEqual(bridge_sha, bridge["sha256"])

        launches = inventory["launches"]
        self.assertEqual(len(launches), 2)
        launch_names = [launch.get("command") for launch in launches]
        self.assertEqual(set(launch_names), {"agent", "serve"})
        self.assertEqual(len(set(launch_names)), 2)

        routes = inventory["routes"]
        self.assertEqual(
            {(route.get("method"), route.get("path")) for route in routes},
            {("POST", "/experimental/m2/command"), ("GET", "/experimental/m2/events")},
        )
        self.assertEqual(len(routes), 2)
        self.assertTrue(all(route.get("protocol") == "m2b/2" for route in routes))
        exclusions = inventory["exclusions"]
        self.assertIsInstance(exclusions, list)
        self.assertTrue(exclusions)
        exclusion_names = [entry.get("interface") for entry in exclusions]
        self.assertEqual(len(exclusion_names), len(set(exclusion_names)))
        for entry in exclusions:
            self.assertTrue({"interface", "reason"}.issubset(entry))
            self.assertTrue(all(isinstance(entry[field], str) and entry[field] for field in ("interface", "reason")))
        self.assertIsInstance(inventory["unresolved"], list)

        commands = inventory["commands"]
        rows = commands if isinstance(commands, list) else list(commands.values())
        self.assertIsInstance(rows, list)
        self.assertTrue(all(isinstance(row, dict) for row in rows))
        ops = [row.get("op") for row in rows]
        self.assertEqual(len(ops), 32)
        self.assertEqual(len(set(ops)), 32)
        self.assertEqual(set(ops), EXPECTED_OPS)
        for row in rows:
            self.assertTrue(COMMAND_FIELDS.issubset(row), f"incomplete public command record for {row.get('op')}")
            self.assertIsInstance(row["inputs"], dict)
            self.assertIsInstance(row["result"], str)
            self.assertIsInstance(row["errors"], list)
            self.assertTrue(all(isinstance(code, str) and code for code in row["errors"]))
            self.assertTrue(all(isinstance(row[field], str) and row[field] for field in ("result", "activation", "durability", "execution", "contracts", "scope")))
            self.assertTrue(all(isinstance(value, str) and value for value in row["inputs"].values()))

        by_op = {row["op"]: row for row in rows}
        for op, expected in EXPECTED_INPUT_FIELDS.items():
            self.assertEqual(set(by_op[op]["inputs"]), expected, f"unexpected public input fields for {op}")

        envelope = inventory["command_envelope"]
        self.assertEqual(set(envelope["required_for_every_command"]), {"id", "op"})
        self.assertTrue(envelope["success_reply"])
        self.assertTrue(envelope["error_reply"])
        self.assertEqual(envelope["jsonl_frame_max_bytes"], 1048576)


class PublicTransportSmoke(unittest.TestCase):
    def run_smoke(self, transport_type, mode):
        with tempfile.TemporaryDirectory(prefix="m2-operation-inventory-") as temp, LoopbackProvider() as provider:
            profile = PublicProfile(temp, provider.url)
            with transport_type(profile) as transport:
                if mode == "agent":
                    self.assertEqual(transport.ready, {"event": "ready", "protocol": "m2a/2"})
                    request = lambda req: transport.request(req)
                    def check(reply, expected):
                        self.assertIs(reply.get("ok"), True)
                        assert_public_result(self, reply.get("result"), expected)
                else:
                    self.assertEqual(transport.ready.get("event"), "ready")
                    self.assertEqual(transport.ready.get("protocol"), "m2b/2")
                    self.assertTrue(transport.url.startswith("http://127.0.0.1:"))
                    status, headers, unauthorized = transport.request({"id": "unauth", "op": "session.execution.active"})
                    self.assertEqual(status, 401)
                    self.assertEqual({name.lower(): value for name, value in headers}.get("www-authenticate"), "Bearer")
                    self.assertEqual(unauthorized, {"id": None, "ok": False, "error": {"code": "UNAUTHORIZED", "message": "UNAUTHORIZED"}})
                    sse_unauthorized_connection, sse_unauthorized, _ = transport.connect_sse()
                    try:
                        self.assertEqual(sse_unauthorized.status, 401)
                        self.assertEqual(sse_unauthorized.getheader("WWW-Authenticate"), "Bearer")
                    finally:
                        sse_unauthorized_connection.close()
                    sse_connection, sse_response, sse_lines = transport.connect_sse(profile.token)
                    try:
                        self.assertEqual(sse_response.status, 200)
                        self.assertTrue(sse_response.getheader("Content-Type", "").startswith("text/event-stream"))
                        self.assertEqual(sse_response.getheader("Cache-Control"), "no-cache")
                        self.assertEqual(sse_lines[:2], ["event: connected", 'data: {"protocol":"m2b/2"}'])
                    finally:
                        sse_connection.close()
                    request = lambda req: transport.request(req, token=profile.token)
                    def check(reply, expected):
                        self.assertEqual(reply.get("ok"), True)
                        assert_public_result(self, reply.get("result"), expected)

                def call(request_id, op, **args):
                    value = {"id": request_id, "op": op, **args}
                    reply = request(value)
                    if mode == "serve":
                        status, _headers, reply = reply
                        self.assertEqual(status, 200)
                        self.assertEqual(reply.get("id"), request_id)
                        self.assertEqual(reply.get("ok"), True, f"public operation failed: {op}")
                        return reply
                    self.assertEqual(reply.get("id"), request_id)
                    self.assertEqual(reply.get("ok"), True, f"public operation failed: {op}")
                    return reply

                def expect_not_found(request_id, op, **args):
                    value = {"id": request_id, "op": op, **args}
                    reply = request(value)
                    if mode == "serve":
                        status, _headers, reply = reply
                        self.assertEqual(status, 404)
                        self.assertEqual(reply.get("id"), request_id)
                        self.assertEqual(reply.get("ok"), False)
                        self.assertEqual(reply.get("error", {}).get("code"), "NOT_FOUND")
                    else:
                        self.assertEqual(reply.get("id"), request_id)
                        assert_error(self, reply, "NOT_FOUND")

                def expect_code(request_id, op, code, status=None, **args):
                    value = {"id": request_id, "op": op, **args}
                    reply = request(value)
                    if mode == "serve":
                        actual_status, _headers, reply = reply
                        if status is not None:
                            self.assertEqual(actual_status, status)
                        self.assertEqual(reply.get("id"), request_id)
                        self.assertEqual(reply.get("ok"), False)
                        self.assertEqual(reply.get("error", {}).get("code"), code)
                    else:
                        self.assertEqual(reply.get("id"), request_id)
                        assert_error(self, reply, code)

                check(call("create", "session.create", sessionID="smoke_session"), {"sessionID": "smoke_session"})
                history = call("history_empty", "session.history", sessionID="smoke_session")["result"]
                self.assertEqual(history.get("sessionID"), "smoke_session")
                self.assertEqual(history.get("messages"), [])
                self.assertEqual(history.get("inbox"), [])
                self.assertIsNone(history.get("lastExecution"))
                check(call("active", "session.execution.active"), [])
                check(call("is_active", "session.execution.isActive", sessionID="smoke_session"), False)
                check(call("idle_interrupt", "session.interrupt", sessionID="smoke_session"), {"interrupted": False})
                check(call("inbox_empty", "session.inbox.list", sessionID="smoke_session"), [])

                check(
                    call("admit", "session.prompt", sessionID="smoke_session", itemID="admit_only", text="public fixture", resume=False),
                    {"sessionID": "smoke_session", "itemID": "admit_only"},
                )
                check(
                    call("enqueue", "session.enqueue", sessionID="smoke_session", itemID="queued", text="queued fixture"),
                    {"sessionID": "smoke_session", "itemID": "queued"},
                )
                check(call("update", "session.inbox.update", sessionID="smoke_session", itemID="queued", delivery="queue"), None)
                inbox = call("inbox_read", "session.inbox.list", sessionID="smoke_session")["result"]
                assert_public_result(self, inbox, [
                    {"itemID": "admit_only", "text": "public fixture", "delivery": "steer"},
                    {"itemID": "queued", "text": "queued fixture", "delivery": "queue"},
                ])
                check(call("cancel", "session.inbox.cancel", sessionID="smoke_session", itemID="queued"), None)
                inbox_after = call("inbox_after_cancel", "session.inbox.list", sessionID="smoke_session")["result"]
                assert_public_result(self, inbox_after, [{"itemID": "admit_only", "text": "public fixture", "delivery": "steer"}])
                history_after = call("history_after_cancel", "session.history", sessionID="smoke_session")["result"]
                self.assertEqual(history_after["messages"], [])
                assert_public_result(self, history_after["inbox"], [{"itemID": "admit_only", "text": "public fixture"}])

                check(call("form_list", "form.list"), [])
                check(call("session_form_list", "session.form.list", sessionID="smoke_session"), [])
                check(call("permission_requests", "permission.request.list"), [])
                check(call("session_permissions", "session.permission.list", sessionID="smoke_session"), [])
                check(call("instruction_entries", "session.instructions.entry.list", sessionID="smoke_session"), [])

                expect_not_found(
                    "missing_form_create",
                    "session.form.create",
                    sessionID="unknown_session",
                    title="Fixture",
                    fields=[{"key": "answer", "type": "string", "required": True}],
                )
                expect_not_found("missing_form_get", "session.form.get", sessionID="unknown_session", formID="frm_unknown")
                expect_not_found("missing_form_reply", "session.form.reply", sessionID="unknown_session", formID="frm_unknown", answer={"answer": "x"})
                expect_not_found("missing_form_cancel", "session.form.cancel", sessionID="unknown_session", formID="frm_unknown")
                expect_code("saved_list_disabled", "permission.saved.list", "PERMISSION_DISABLED", 400 if mode == "serve" else None)
                expect_code("saved_remove_disabled", "permission.saved.remove", "PERMISSION_DISABLED", savedID="saved_missing")
                expect_code(
                    "permission_create_disabled",
                    "session.permission.create",
                    "PERMISSION_DISABLED",
                    sessionID="smoke_session",
                    action="read",
                    resources=["cases/*"],
                )
                expect_code("permission_get_disabled", "session.permission.get", "PERMISSION_DISABLED", sessionID="smoke_session", requestID="request_missing")
                expect_code("permission_reply_disabled", "session.permission.reply", "PERMISSION_DISABLED", sessionID="smoke_session", requestID="request_missing", decision="reject")
                expect_not_found("missing_instruction_put", "session.instructions.entry.put", sessionID="unknown_session", key="smoke.entry", value="fixture")
                expect_not_found("missing_instruction_remove", "session.instructions.entry.remove", sessionID="unknown_session", key="smoke.entry")
                expect_code(
                    "permissions_on_session_create_disabled",
                    "session.create",
                    "PERMISSION_DISABLED",
                    sessionID="permissions_disabled",
                    permissions=[{"action": "read", "resource": "*", "effect": "ask"}],
                )
                expect_not_found("permissions_disabled_session_absent", "session.history", sessionID="permissions_disabled")

                for request_id, op, args in [
                    ("missing_resume", "session.resume", {"sessionID": "unknown_session"}),
                    ("missing_prompt", "session.prompt", {"sessionID": "unknown_session", "itemID": "unknown_input", "text": "fixture", "resume": False}),
                    ("missing_steer", "session.steer", {"sessionID": "unknown_session", "itemID": "unknown_steer", "text": "fixture"}),
                    ("missing_wake", "session.wake", {"sessionID": "unknown_session"}),
                    ("missing_idle", "session.awaitIdle", {"sessionID": "unknown_session"}),
                    ("missing_active", "session.execution.isActive", {"sessionID": "unknown_session"}),
                    ("missing_interrupt", "session.interrupt", {"sessionID": "unknown_session"}),
                    ("missing_drain", "session.drain", {"sessionID": "unknown_session"}),
                ]:
                    expect_not_found(request_id, op, **args)

                unknown = request({"id": "unknown_op", "op": "m2.operation.inventory.unknown"})
                if mode == "serve":
                    status, _headers, unknown = unknown
                    self.assertEqual(status, 400)
                    self.assertEqual(unknown.get("ok"), False)
                    self.assertEqual(unknown.get("error", {}).get("code"), "INVALID_REQUEST")
                else:
                    assert_error(self, unknown, "INVALID_REQUEST")

                self.assertEqual(provider.requests, 0, "recognition smoke reached the provider")
                check(call("close", "close"), None)
                if mode == "agent":
                    transport.process.wait(timeout=10)
                    self.assertEqual(transport.process.returncode, 0)
                else:
                    transport.process.wait(timeout=10)
                    self.assertEqual(transport.process.returncode, 0)

            self.assertEqual(provider.requests, 0, "cleanup caused provider traffic")

    def test_jsonl_public_commands_and_extensions(self):
        self.run_smoke(JsonlTransport, "agent")

    def test_http_public_commands_auth_sse_and_extensions(self):
        self.run_smoke(HttpTransport, "serve")


def command_ok(test, transport, request_id, op, timeout=10, **args):
    status, _headers, reply = transport.request({"id": request_id, "op": op, **args}, token=transport.profile.token, timeout=timeout)
    test.assertEqual(status, 200)
    test.assertEqual(reply.get("id"), request_id)
    test.assertIs(reply.get("ok"), True)
    return reply.get("result")


def command_error(test, transport, request_id, op, code, **args):
    status, _headers, reply = transport.request({"id": request_id, "op": op, **args}, token=transport.profile.token)
    test.assertEqual(reply.get("id"), request_id)
    assert_error(test, reply, code)
    return status, reply.get("error")


class HttpForwardingTests(unittest.TestCase):
    def test_plugin_selection_forwarding_and_validation(self):
        with tempfile.TemporaryDirectory(prefix="m2-plugin-forwarding-") as temp, LoopbackProvider() as provider:
            effect_root = required_env("OPENCODE_TEST_EFFECT_ROOT")
            node_modules = Path(temp) / "node_modules"
            node_modules.mkdir()
            os.symlink(effect_root, node_modules / "effect", target_is_directory=True)
            bun_wrapper = Path(temp) / "bun-wrapper"
            bun_wrapper.write_text(
                "#!/bin/sh\nexec " + shlex.quote(str(required_env("OPENCODE_BUN"))) + ' --no-install --no-env-file "$@"\n',
                encoding="utf-8",
            )
            bun_wrapper.chmod(0o755)
            profile = PublicProfile(temp, provider.url, bun_wrapper=bun_wrapper, effect_root=effect_root)
            plugin = Path(temp) / "inert-effect.ts"
            plugin.write_text(
                'import { Effect } from "effect"; export default { id: "fixture.m2-inert", effect: () => Effect.void }',
                encoding="utf-8",
            )
            plugin_path = str(plugin.resolve())
            with HttpTransport(profile, startup_timeout=90) as transport:
                result = command_ok(
                    self,
                    transport,
                    "plugin_valid",
                    "session.create",
                    timeout=90,
                    sessionID="plugin_selected",
                    plugins={"mode": "effect", "paths": [plugin_path]},
                )
                self.assertEqual(result, {"sessionID": "plugin_selected"})
                history = command_ok(self, transport, "plugin_history", "session.history", sessionID="plugin_selected")
                assert_public_result(
                    self,
                    history,
                    {"sessionID": "plugin_selected", "pluginSelection": {"mode": "effect", "paths": [plugin_path]}},
                )

                command_error(
                    self,
                    transport,
                    "plugin_bad_mode",
                    "session.create",
                    "INVALID_REQUEST",
                    sessionID="plugin_bad_mode",
                    plugins={"mode": "invalid", "paths": [plugin_path]},
                )
                command_error(
                    self,
                    transport,
                    "plugin_missing_file",
                    "session.create",
                    "INVALID_REQUEST",
                    sessionID="plugin_missing_file",
                    plugins={"mode": "effect", "paths": [str(Path(temp, "missing.ts").resolve())]},
                )
                for request_id, session_id in [("bad_mode_absent", "plugin_bad_mode"), ("missing_file_absent", "plugin_missing_file")]:
                    command_error(self, transport, request_id, "session.history", "NOT_FOUND", sessionID=session_id)
                self.assertEqual(provider.requests, 0)
                command_ok(self, transport, "plugin_close", "close")
                transport.process.wait(timeout=10)
                self.assertEqual(transport.process.returncode, 0)

    def test_forms_forward_nested_fields_answers_and_errors(self):
        with tempfile.TemporaryDirectory(prefix="m2-form-forwarding-") as temp, LoopbackProvider() as provider:
            profile = PublicProfile(temp, provider.url)
            with HttpTransport(profile) as transport:
                session_id = "form_forwarding"
                command_ok(self, transport, "form_session", "session.create", sessionID=session_id)
                fields = [
                    {
                        "key": "choice",
                        "type": "string",
                        "title": "Choice",
                        "description": "Choose one",
                        "required": True,
                        "options": [{"value": "alpha", "label": "Alpha", "description": "first"}],
                    }
                ]
                metadata = {"fixture": {"nested": ["forwarded", "Привет 🌱"]}, "revision": 3}
                form_info = {
                    "id": "frm_forwarded",
                    "sessionID": session_id,
                    "title": "Forwarded form",
                    "fields": fields,
                    "metadata": metadata,
                }
                created = command_ok(
                    self,
                    transport,
                    "form_create",
                    "session.form.create",
                    sessionID=session_id,
                    formID="frm_forwarded",
                    title=form_info["title"],
                    fields=fields,
                    metadata=metadata,
                )
                assert_public_result(self, created, form_info)
                pending = {**form_info, "state": {"status": "pending"}}
                assert_public_result(self, command_ok(self, transport, "form_get", "session.form.get", sessionID=session_id, formID="frm_forwarded"), pending)
                assert_public_result(self, command_ok(self, transport, "form_global_list", "form.list"), [form_info])
                assert_public_result(self, command_ok(self, transport, "form_session_list", "session.form.list", sessionID=session_id), [form_info])
                command_error(
                    self,
                    transport,
                    "form_duplicate",
                    "session.form.create",
                    "FORM_ALREADY_EXISTS",
                    sessionID=session_id,
                    formID="frm_forwarded",
                    title="Replacement",
                    fields=fields,
                )

                command_error(
                    self,
                    transport,
                    "form_invalid_answer",
                    "session.form.reply",
                    "INVALID_ANSWER",
                    sessionID=session_id,
                    formID="frm_forwarded",
                    answer={"unknown": "value"},
                )
                assert_public_result(self, command_ok(self, transport, "form_pending_after_error", "session.form.get", sessionID=session_id, formID="frm_forwarded"), pending)
                command_ok(self, transport, "form_reply", "session.form.reply", sessionID=session_id, formID="frm_forwarded", answer={"choice": "alpha"})
                answered = {**form_info, "state": {"status": "answered", "answer": {"choice": "alpha"}}}
                assert_public_result(self, command_ok(self, transport, "form_answered", "session.form.get", sessionID=session_id, formID="frm_forwarded"), answered)

                cancelled_info = {"id": "frm_cancelled", "sessionID": session_id, "title": "Cancel form", "fields": fields}
                command_ok(self, transport, "form_create_cancel", "session.form.create", sessionID=session_id, formID="frm_cancelled", title="Cancel form", fields=fields)
                command_ok(self, transport, "form_cancel", "session.form.cancel", sessionID=session_id, formID="frm_cancelled")
                assert_public_result(self, command_ok(self, transport, "form_cancelled", "session.form.get", sessionID=session_id, formID="frm_cancelled"), {**cancelled_info, "state": {"status": "cancelled"}})
                command_error(self, transport, "form_invalid_definition", "session.form.create", "INVALID_FORM", sessionID=session_id, formID="frm_invalid", title="Invalid", fields=[])
                command_error(self, transport, "form_invalid_not_created", "session.form.get", "FORM_NOT_FOUND", sessionID=session_id, formID="frm_invalid")
                assert_public_result(self, command_ok(self, transport, "form_list_settled", "form.list"), [])
                self.assertEqual(provider.requests, 0)
                command_ok(self, transport, "form_close", "close")
                transport.process.wait(timeout=10)
                self.assertEqual(transport.process.returncode, 0)

    def test_permission_profile_forwarding_and_saved_project_scope(self):
        with tempfile.TemporaryDirectory(prefix="m2-permission-forwarding-") as temp, LoopbackProvider() as provider:
            permission_config = Path(temp) / "permissions.json"
            permission_config.write_text(
                json.dumps({"projectID": "fixture_project", "agentRules": [{"action": "read", "resource": "*", "effect": "ask"}]}),
                encoding="utf-8",
            )
            profile = PublicProfile(temp, provider.url, permission_config=permission_config, tool_policy="question")
            with HttpTransport(profile) as transport:
                session_id = "permission_forwarding"
                command_ok(self, transport, "permission_session", "session.create", sessionID=session_id)
                assert_public_result(self, command_ok(self, transport, "saved_initial", "permission.saved.list", projectID="fixture_project"), [])

                def create_request(suffix):
                    return command_ok(
                        self,
                        transport,
                        f"permission_create_{suffix}",
                        "session.permission.create",
                        sessionID=session_id,
                        action="read",
                        resources=["cases/a.txt"],
                        save=["cases/*"],
                        source={"type": "tool", "messageID": f"message_{suffix}", "id": f"tool_{suffix}"},
                        metadata={"fixture": suffix, "nested": {"label": "разрешение"}},
                        message=f"pending {suffix}",
                    )

                once = create_request("once")
                self.assertEqual(once.get("effect"), "ask")
                request_id = once.get("id")
                self.assertTrue(isinstance(request_id, str) and request_id)
                request_info = command_ok(self, transport, "permission_get_once", "session.permission.get", sessionID=session_id, requestID=request_id)
                assert_public_result(self, request_info, {
                    "id": request_id,
                    "sessionID": session_id,
                    "action": "read",
                    "resources": ["cases/a.txt"],
                    "source": {"type": "tool", "messageID": "message_once", "id": "tool_once"},
                    "metadata": {"fixture": "once", "nested": {"label": "разрешение"}},
                })
                assert_public_result(self, command_ok(self, transport, "permission_pending_global", "permission.request.list"), [request_info])
                assert_public_result(self, command_ok(self, transport, "permission_pending_session", "session.permission.list", sessionID=session_id), [request_info])
                command_ok(self, transport, "permission_reply_once", "session.permission.reply", sessionID=session_id, requestID=request_id, decision="once", message="one use")
                assert_public_result(self, command_ok(self, transport, "permission_once_saved", "permission.saved.list", projectID="fixture_project"), [])

                always = create_request("always")
                always_id = always.get("id")
                self.assertEqual(always.get("effect"), "ask")
                command_ok(self, transport, "permission_get_always", "session.permission.get", sessionID=session_id, requestID=always_id)
                command_ok(self, transport, "permission_reply_always", "session.permission.reply", sessionID=session_id, requestID=always_id, decision="always", message="remember")
                saved = command_ok(self, transport, "saved_list", "permission.saved.list", projectID="fixture_project")
                self.assertEqual(len(saved), 1)
                saved_id = saved[0]["id"]
                assert_public_result(self, saved[0], {"projectID": "fixture_project", "action": "read", "resource": "cases/*"})
                self.assertIsInstance(saved[0].get("time", {}).get("created"), (int, float))
                self.assertIsInstance(saved[0].get("time", {}).get("updated"), (int, float))
                assert_public_result(self, command_ok(self, transport, "saved_other_project", "permission.saved.list", projectID="other_project"), [])
                command_ok(self, transport, "saved_remove", "permission.saved.remove", savedID=saved_id)
                assert_public_result(self, command_ok(self, transport, "saved_after_remove", "permission.saved.list", projectID="fixture_project"), [])
                command_ok(self, transport, "saved_remove_missing", "permission.saved.remove", savedID="saved_missing")

                reject = create_request("reject")
                reject_id = reject.get("id")
                self.assertEqual(reject.get("effect"), "ask")
                command_ok(self, transport, "permission_get_reject", "session.permission.get", sessionID=session_id, requestID=reject_id)
                command_ok(self, transport, "permission_reply_reject", "session.permission.reply", sessionID=session_id, requestID=reject_id, decision="reject", message="declined")
                assert_public_result(self, command_ok(self, transport, "permission_pending_final", "permission.request.list"), [])
                self.assertEqual(provider.requests, 0)
                command_ok(self, transport, "permission_close", "close")
                transport.process.wait(timeout=10)
                self.assertEqual(transport.process.returncode, 0)

    def test_instruction_entries_forward_unicode_json(self):
        with tempfile.TemporaryDirectory(prefix="m2-instruction-forwarding-") as temp, LoopbackProvider() as provider:
            profile = PublicProfile(temp, provider.url)
            with HttpTransport(profile) as transport:
                session_id = "instruction_forwarding"
                command_ok(self, transport, "instruction_session", "session.create", sessionID=session_id)
                first = {"message": "Привет 🌱", "nested": {"items": [None, True, 2.5, "漢字"]}}
                second = {"message": "Résumé — обновлено", "nested": {"items": ["✨", 7]}}
                assert_public_result(self, command_ok(self, transport, "instruction_empty", "session.instructions.entry.list", sessionID=session_id), [])
                command_ok(self, transport, "instruction_put", "session.instructions.entry.put", sessionID=session_id, key="api.forwarding", value=first)
                assert_public_result(self, command_ok(self, transport, "instruction_read", "session.instructions.entry.list", sessionID=session_id), [{"key": "api.forwarding", "value": first}])
                command_ok(self, transport, "instruction_replace", "session.instructions.entry.put", sessionID=session_id, key="api.forwarding", value=second)
                assert_public_result(self, command_ok(self, transport, "instruction_replaced", "session.instructions.entry.list", sessionID=session_id), [{"key": "api.forwarding", "value": second}])
                command_error(self, transport, "instruction_bad_key", "session.instructions.entry.put", "INVALID_REQUEST", sessionID=session_id, key="Bad Key", value="untouched")
                command_ok(self, transport, "instruction_remove", "session.instructions.entry.remove", sessionID=session_id, key="api.forwarding")
                command_ok(self, transport, "instruction_remove_absent", "session.instructions.entry.remove", sessionID=session_id, key="api.forwarding")
                assert_public_result(self, command_ok(self, transport, "instruction_empty_after_remove", "session.instructions.entry.list", sessionID=session_id), [])
                self.assertEqual(provider.requests, 0)
                command_ok(self, transport, "instruction_close", "close")
                transport.process.wait(timeout=10)
                self.assertEqual(transport.process.returncode, 0)


if __name__ == "__main__":
    unittest.main()
