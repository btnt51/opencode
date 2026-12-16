"""Public HTTP checks for login credentials on native model requests."""

import base64
import hashlib
import http.server
import json
import os
import queue
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen


LOGIN_FIXTURE_SHA256 = "c1c7547de6193d1d6d5a3a62b5597366abd2f54e68251b22f08fdb413b60bdb0"
COMPANION_SHA256 = "b55629dcd9aa4518d31ed50680b1f52389a8cd03764b0cfac878e2e610e08686"
ACCESS_SECRET = "fixture-access-secret"
REFRESH_SECRET = "fixture-refresh-secret"
MODEL_URL = "http://127.0.0.1:49377/v1"


class ReceiverState:
    def __init__(self):
        self.lock = threading.Lock()
        self.count = 0
        self.paths_valid = True
        self.authorization_checks = []


def receiver_handler(state):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            header_values = [value for _, value in self.headers.items()]
            authorization_values = self.headers.get_all("Authorization", [])
            other_header_values = [value for name, value in self.headers.items() if name.lower() != "authorization"]
            refresh_in_headers = any(REFRESH_SECRET in value for value in header_values)
            access_in_body = ACCESS_SECRET.encode("ascii") in body
            refresh_in_body = REFRESH_SECRET.encode("ascii") in body
            with state.lock:
                state.count += 1
                state.paths_valid = state.paths_valid and self.path == "/v1/chat/completions"
                if state.count == 1:
                    first_clean = (not authorization_values and not any(ACCESS_SECRET in value or REFRESH_SECRET in value
                                                                         for value in header_values)
                                   and not access_in_body and not refresh_in_body)
                    state.authorization_checks.append("first-clean" if first_clean else "unexpected")
                elif state.count == 2:
                    access_only = (len(authorization_values) == 1
                                   and authorization_values[0] == "Bearer " + ACCESS_SECRET
                                   and not any(ACCESS_SECRET in value or REFRESH_SECRET in value
                                               for value in other_header_values)
                                   and not refresh_in_headers and not access_in_body and not refresh_in_body)
                    state.authorization_checks.append("second-access-only" if access_only else "unexpected")
                else:
                    state.authorization_checks.append("unexpected-count")
                accepted = state.authorization_checks[-1] in {"first-clean", "second-access-only"}
                expected_access = state.authorization_checks[-1] == "second-access-only"
            result = ("TOKEN_AVAILABLE" if expected_access else "TOKEN_ABSENT") if accepted else "TOKEN_AUTH_MISMATCH"
            body = (
                'data: {"choices":[{"index":0,"delta":{"content":"' + result +
                '"},"finish_reason":null}]}\n\n'
                'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
                'data: [DONE]\n\n'
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    return Handler


class EventStream:
    def __init__(self, response):
        self.response = response
        self.events = queue.Queue()
        self.pending = []
        self.raw = bytearray()
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        data_lines = []
        try:
            for raw_line in self.response:
                self.raw.extend(raw_line)
                line = raw_line.decode("utf-8").rstrip("\r\n")
                if not line:
                    if data_lines:
                        payload = json.loads("\n".join(data_lines))
                        self.events.put(("event", payload))
                    data_lines = []
                    continue
                if line.startswith(":"):
                    continue
                field, separator, value = line.partition(":")
                if field == "data":
                    data_lines.append(value[1:] if separator and value.startswith(" ") else value)
        except Exception:
            self.events.put(("error", None))
        finally:
            self.events.put(("eof", None))

    def wait(self, predicate, timeout=30):
        for index, (_, payload) in enumerate(self.pending):
            if predicate(payload):
                return self.pending.pop(index)[1]
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                kind, payload = self.events.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if kind == "error":
                raise AssertionError("event stream contained invalid JSON")
            if kind == "eof":
                break
            if predicate(payload):
                return payload
            self.pending.append((kind, payload))
        raise AssertionError("timed out waiting for expected session execution event")

    def close(self):
        self.response.close()
        self.thread.join(timeout=3)


class ProviderTokenTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-provider-token-")
        self.profile = Path(self.temp.name).resolve()
        self.receiver_state = ReceiverState()
        self.receiver = http.server.ThreadingHTTPServer(("127.0.0.1", 49377), receiver_handler(self.receiver_state))
        self.receiver.daemon_threads = True
        self.receiver_thread = threading.Thread(target=self.receiver.serve_forever, daemon=True)
        self.receiver_thread.start()
        self.process = None
        self.stdout_lines = queue.Queue()
        self.stdout_bytes = bytearray()
        self.stderr_bytes = bytearray()
        self.output_threads = []
        self.public_values = []
        self.event_stream = None

    def tearDown(self):
        if self.event_stream is not None:
            self.event_stream.close()
        if self.process is not None and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=2)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=3)
        for thread in self.output_threads:
            thread.join(timeout=3)
        if self.process is not None:
            for stream in (self.process.stdout, self.process.stderr):
                if stream is not None:
                    stream.close()
        self.receiver.shutdown()
        self.receiver.server_close()
        self.receiver_thread.join(timeout=3)
        self.temp.cleanup()

    def auth(self, token):
        return "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")

    def remember(self, value):
        self.assert_no_secret(value, "public response")
        self.public_values.append(value)
        return value

    def contains_secret(self, value):
        if isinstance(value, (bytes, bytearray)):
            return ACCESS_SECRET.encode("ascii") in value or REFRESH_SECRET.encode("ascii") in value
        if isinstance(value, dict):
            return any(self.contains_secret(key) or self.contains_secret(item) for key, item in value.items())
        if isinstance(value, list):
            return any(self.contains_secret(item) for item in value)
        if isinstance(value, str):
            return ACCESS_SECRET in value or REFRESH_SECRET in value
        return False

    def assert_no_secret(self, value, surface):
        if self.contains_secret(value):
            self.fail("credential secret appeared in " + surface)

    def api(self, base, token, path, body=None, timeout=10, accept=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": self.auth(token)}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if accept:
            headers["Accept"] = accept
        request = Request(base + path, data=data, method="POST" if data is not None else "GET", headers=headers)
        try:
            with urlopen(request, timeout=timeout) as response:
                status = response.status
                payload = response.read()
        except HTTPError as error:
            status, payload = error.code, error.read()
        value = None if not payload else json.loads(payload)
        if value is not None:
            self.remember(value)
        return status, value

    def output_reader(self, stream, target, ready_queue=None):
        if ready_queue is None:
            while True:
                chunk = stream.read(4096)
                if not chunk:
                    break
                target.extend(chunk)
            return
        for line in iter(stream.readline, b""):
            target.extend(line)
            ready_queue.put(line)

    def read_ready(self, timeout=70):
        deadline = time.monotonic() + timeout
        buffer = bytearray()
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                self.fail("serve exited before ready")
            try:
                line = self.stdout_lines.get(timeout=min(0.1, deadline - time.monotonic()))
            except queue.Empty:
                continue
            buffer.extend(line)
            try:
                value = json.loads(bytes(buffer).strip())
            except (UnicodeDecodeError, json.JSONDecodeError):
                buffer.clear()
                continue
            if value.get("event") == "ready" and value.get("url"):
                return value["url"].rstrip("/")
            buffer.clear()
        self.fail("serve ready event not received within 70 seconds")

    def start_profile(self):
        root = self.profile / "ROOT"
        home, xdg_config, xdg_data, xdg_cache, tmp = [self.profile / item for item in
                                                       ("home", "xdg-config", "xdg-data", "xdg-cache", "tmp")]
        empty_config = self.profile / "empty-config"
        plugin_dir = self.profile / "plugins"
        for path in (root, home, xdg_config, xdg_data, xdg_cache, tmp, empty_config, plugin_dir):
            path.mkdir(parents=True, exist_ok=True)
        login_source = os.environ.get("OPENCODE_TEST_LOGIN_PLUGIN")
        plugin_root = os.environ.get("OPENCODE_TEST_PLUGIN_ROOT")
        effect_root = os.environ.get("OPENCODE_TEST_EFFECT_ROOT")
        for name, value in (("OPENCODE_TEST_LOGIN_PLUGIN", login_source),
                            ("OPENCODE_TEST_PLUGIN_ROOT", plugin_root),
                            ("OPENCODE_TEST_EFFECT_ROOT", effect_root)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        login_bytes = Path(login_source).read_bytes()
        companion_path = Path(__file__).resolve().parent / "token_consumer.ts"
        companion_bytes = companion_path.read_bytes()
        self.assertEqual(hashlib.sha256(login_bytes).hexdigest(), LOGIN_FIXTURE_SHA256, "login fixture hash mismatch")
        self.assertEqual(hashlib.sha256(companion_bytes).hexdigest(), COMPANION_SHA256, "companion plugin hash mismatch")
        login_copy = plugin_dir / "login_plugin.ts"
        companion_copy = plugin_dir / "token_consumer.ts"
        login_copy.write_bytes(login_bytes)
        companion_copy.write_bytes(companion_bytes)
        package_root = plugin_dir / "node_modules"
        namespace = package_root / "@opencode"
        namespace.mkdir(parents=True)
        (namespace / "plugin").symlink_to(plugin_root, target_is_directory=True)
        (package_root / "effect").symlink_to(effect_root, target_is_directory=True)
        fixture_hash = hashlib.sha256(login_copy.read_bytes()).hexdigest()
        companion_hash = hashlib.sha256(companion_copy.read_bytes()).hexdigest()
        self.assertEqual(fixture_hash, LOGIN_FIXTURE_SHA256)
        self.assertEqual(companion_hash, COMPANION_SHA256)
        self.assertEqual(list(empty_config.iterdir()), [])
        token = uuid.uuid4().hex
        self.assertGreaterEqual(len(token), 32)
        self.assertLessEqual(len(token), 128)
        binary = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        host = os.environ.get("OPENCODE_BRIDGE_HOST")
        for name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun), ("OPENCODE_BRIDGE_HOST", host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "TMPDIR": str(tmp),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        self.process = subprocess.Popen(
            [binary, "serve", "--db", str(self.profile / "token.sqlite"), "--directory", str(root),
             "--base-url", MODEL_URL, "--model", "token-model", "--bun", bun, "--host", host, "--port", "0",
             "--step-accounting", "logical", "--instructions", "v2", "--instruction-config", str(empty_config),
             "--tool-policy", "none", "--timeout-ms", "15000", "--max-steps", "1", "--tui-compat", "on",
             "--plugin-mode", "effect", "--plugin", str(login_copy), "--plugin", str(companion_copy)],
            cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True,
        )
        stdout_thread = threading.Thread(target=self.output_reader, args=(self.process.stdout, self.stdout_bytes, self.stdout_lines), daemon=True)
        stderr_thread = threading.Thread(target=self.output_reader, args=(self.process.stderr, self.stderr_bytes), daemon=True)
        self.output_threads.extend((stdout_thread, stderr_thread))
        stdout_thread.start()
        stderr_thread.start()
        return {"url": self.read_ready(), "token": token, "root": root, "tmp": tmp,
                "empty_config": empty_config, "login_source": Path(login_source), "login_source_bytes": login_bytes,
                "login_copy": login_copy, "login_bytes": login_bytes, "companion_copy": companion_copy,
                "companion_source": companion_path, "companion_bytes": companion_bytes, "plugin_dir": plugin_dir}

    def open_events(self, server):
        request = Request(server["url"] + "/api/event", headers={
            "Authorization": self.auth(server["token"]), "Accept": "text/event-stream",
        })
        response = urlopen(request, timeout=10)
        self.assertEqual(response.status, 200)
        self.assertTrue(response.headers.get("Content-Type", "").lower().startswith("text/event-stream"))
        self.event_stream = EventStream(response)
        return self.event_stream

    def command(self, server, body, timeout=10):
        request = Request(server["url"] + "/experimental/m2/command", data=json.dumps(body).encode("utf-8"),
                          method="POST", headers={"Authorization": "Bearer " + server["token"],
                                                   "Content-Type": "application/json"})
        with urlopen(request, timeout=timeout) as response:
            self.assertEqual(response.status, 200)
            value = json.loads(response.read())
        self.remember(value)
        self.assertEqual(value.get("id"), body["id"])
        self.assertIs(value.get("ok"), True)
        self.assertIn("result", value)
        return value["result"]

    def assert_history(self, history, expected_pairs, last_item):
        self.assertEqual(history["sessionID"], "token-session")
        self.assertEqual(history["inbox"], [])
        messages = history["messages"]
        projection = []
        for message in messages:
            if message.get("role") == "user":
                projection.append(("user", message.get("itemID"), message.get("content")))
            elif message.get("role") == "assistant":
                projection.append(("assistant", None, message.get("content")))
        self.assertEqual(projection, expected_pairs)
        execution = history["lastExecution"]
        self.assertEqual(execution["itemID"], last_item)
        self.assertEqual(execution["status"], "completed")
        self.assertIsNone(execution["reason"])
        self.assertEqual(execution["steps"], 1)

    def find_strings(self, value):
        if isinstance(value, dict):
            return [text for key, item in value.items() for text in ([key] if isinstance(key, str) else []) + self.find_strings(item)]
        if isinstance(value, list):
            return [text for item in value for text in self.find_strings(item)]
        return [value] if isinstance(value, str) else []

    def poll_integration_methods(self, server):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            status, value = self.api(server["url"], server["token"], "/api/integration/fixture-login", timeout=remaining)
            self.assertLessEqual(time.monotonic(), deadline, "integration registration response arrived too late")
            if status == 404:
                self.assertIn("IntegrationNotFoundError", self.find_strings(value))
                self.assertIn("fixture-login", self.find_strings(value))
            elif status == 200:
                data = value["data"]
                connections = data["connections"]
                self.assertEqual(connections, [])
                if any(method.get("id") == "fixture-code" and method.get("type") == "oauth"
                       for method in data["methods"]):
                    return
            else:
                self.fail("integration discovery returned an unexpected HTTP status")
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("fixture-code OAuth integration did not register within 10 seconds")

    def await_execution(self, stream):
        event = stream.wait(lambda item: isinstance(item, dict)
                            and item.get("type") == "session.execution.succeeded"
                            and item.get("data", {}).get("sessionID") == "token-session")
        self.assertEqual(event.get("type"), "session.execution.succeeded")

    def scan_private_surfaces(self, server, stream, marker_path):
        if stream is not None:
            self.assert_no_secret(bytes(stream.raw), "event stream")
            self.assert_no_secret(stream.pending, "event stream")
        for value in self.public_values:
            self.assert_no_secret(value, "public API response")
        if marker_path.exists():
            marker_bytes = marker_path.read_bytes()
            self.assert_no_secret(marker_bytes, "login marker")
        self.assert_no_secret(bytes(self.stdout_bytes), "application stdout")
        self.assert_no_secret(bytes(self.stderr_bytes), "application stderr")

    def bridge_profiles(self, tmp):
        paths = []
        for path in tmp.iterdir():
            if not path.name.startswith("opencode-rust-bridge-"):
                continue
            self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
            self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
            paths.append(path)
        return paths

    def close_server(self, server, bridge_paths):
        self.assertIsNone(self.process.poll(), "server exited before close")
        self.assertTrue(bridge_paths, "no bridge profile was observed before close")
        deadline = time.monotonic() + 10
        result = self.command(server, {"id": "close", "op": "close"}, timeout=max(0.1, deadline - time.monotonic()))
        self.assertLessEqual(time.monotonic(), deadline, "close response arrived after deadline")
        self.assertIsNone(result)
        self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        for thread in self.output_threads:
            thread.join(timeout=max(0, deadline - time.monotonic()))
        while time.monotonic() < deadline:
            current = self.bridge_profiles(server["tmp"])
            if not current and all(not path.exists() for path in bridge_paths):
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("bridge profiles remained after close")

    def test_oauth_credential_is_applied_only_to_matching_model_requests(self):
        server = self.start_profile()
        marker_path = server["root"] / "login-events.jsonl"
        try:
            status, session = self.api(server["url"], server["token"], "/api/session", {
                "id": "token-session", "title": "token test", "location": {"directory": str(server["root"])},
            })
            self.assertEqual(status, 200)
            self.assertEqual(session["data"]["id"], "token-session")
            self.poll_integration_methods(server)
            stream = self.open_events(server)
            with self.receiver_state.lock:
                self.assertEqual(self.receiver_state.count, 0, "provider was called before the first prompt")

            before = self.command(server, {"id": "before", "op": "session.prompt", "sessionID": "token-session",
                                           "itemID": "before-login", "text": "BEFORE_LOGIN"})
            self.assertEqual(before["sessionID"], "token-session")
            self.assertEqual(before["itemID"], "before-login")
            idle_before = self.command(server, {"id": "idle-before", "op": "session.awaitIdle", "sessionID": "token-session"}, timeout=30)
            self.assertIsNone(idle_before)
            history_before = self.command(server, {"id": "history-before", "op": "session.history", "sessionID": "token-session"})
            self.assert_history(history_before, [
                ("user", "before-login", "BEFORE_LOGIN"), ("assistant", None, "TOKEN_ABSENT"),
            ], "before-login")
            self.await_execution(stream)
            with self.receiver_state.lock:
                self.assertEqual(self.receiver_state.count, 1)
                self.assertTrue(self.receiver_state.paths_valid)
                self.assertEqual(self.receiver_state.authorization_checks, ["first-clean"])

            status, connected = self.api(server["url"], server["token"],
                                         "/api/integration/fixture-login/connect/oauth", {
                                             "methodID": "fixture-code", "label": "Fixture Account",
                                         })
            self.assertEqual(status, 200)
            attempt_id = connected["data"]["attemptID"]
            status, completed = self.api(server["url"], server["token"],
                                         "/api/integration/fixture-login/connect/oauth/" + quote(attempt_id, safe="") + "/complete",
                                         {"code": "fixture-code"})
            self.assertEqual(status, 204)
            self.assertIsNone(completed)
            attempt_path = "/api/integration/fixture-login/connect/oauth/" + quote(attempt_id, safe="")
            status, attempt = self.api(server["url"], server["token"], attempt_path)
            self.assertEqual(status, 200)
            self.assertEqual(attempt["data"]["status"], "complete")
            status, integration = self.api(server["url"], server["token"], "/api/integration/fixture-login")
            self.assertEqual(status, 200)
            connections = integration["data"]["connections"]
            self.assertEqual(len(connections), 1)
            connection = connections[0]
            self.assertEqual(connection["type"], "credential")
            self.assertTrue(connection.get("id"))
            self.assertEqual(connection["method"], "oauth")
            self.assertEqual(connection["label"], "Fixture Account")

            after = self.command(server, {"id": "after", "op": "session.prompt", "sessionID": "token-session",
                                          "itemID": "after-login", "text": "AFTER_LOGIN"})
            self.assertEqual(after["sessionID"], "token-session")
            self.assertEqual(after["itemID"], "after-login")
            idle_after = self.command(server, {"id": "idle-after", "op": "session.awaitIdle", "sessionID": "token-session"}, timeout=30)
            self.assertIsNone(idle_after)
            history_after = self.command(server, {"id": "history-after", "op": "session.history", "sessionID": "token-session"})
            self.assert_history(history_after, [
                ("user", "before-login", "BEFORE_LOGIN"), ("assistant", None, "TOKEN_ABSENT"),
                ("user", "after-login", "AFTER_LOGIN"), ("assistant", None, "TOKEN_AVAILABLE"),
            ], "after-login")
            self.await_execution(stream)
            stream.close()
            self.event_stream = None

            marker = [json.loads(line) for line in marker_path.read_text(encoding="utf-8").splitlines()]
            self.assert_no_secret(marker, "login marker")
            expected_marker = [
                {"event": "authorize"}, {"event": "callback", "code": "fixture-code"},
                {"event": "attempt.closed"},
            ]
            if marker != expected_marker:
                self.fail("login marker events differ from the expected sequence")
            with self.receiver_state.lock:
                self.assertEqual(self.receiver_state.count, 2)
                self.assertTrue(self.receiver_state.paths_valid)
                self.assertEqual(self.receiver_state.authorization_checks, ["first-clean", "second-access-only"])
            self.assertEqual(list(server["empty_config"].iterdir()), [])
            if server["login_source"].read_bytes() != server["login_source_bytes"]:
                self.fail("login fixture source bytes changed")
            if server["login_copy"].read_bytes() != server["login_bytes"]:
                self.fail("temporary login fixture copy bytes changed")
            if server["companion_source"].read_bytes() != server["companion_bytes"]:
                self.fail("companion fixture source bytes changed")
            if server["companion_copy"].read_bytes() != server["companion_bytes"]:
                self.fail("temporary companion fixture copy bytes changed")
            self.assertEqual(hashlib.sha256(server["login_copy"].read_bytes()).hexdigest(), LOGIN_FIXTURE_SHA256)
            self.assertEqual(hashlib.sha256(server["companion_copy"].read_bytes()).hexdigest(), COMPANION_SHA256)
            self.scan_private_surfaces(server, stream, marker_path)
            bridge_paths = self.bridge_profiles(server["tmp"])
            self.close_server(server, bridge_paths)
            self.scan_private_surfaces(server, stream, marker_path)
        finally:
            if self.process is not None and self.process.poll() is None:
                try:
                    bridge_paths = self.bridge_profiles(server["tmp"])
                    self.close_server(server, bridge_paths)
                except Exception:
                    try:
                        os.killpg(self.process.pid, signal.SIGTERM)
                        self.process.wait(timeout=2)
                    except (ProcessLookupError, subprocess.TimeoutExpired):
                        try:
                            os.killpg(self.process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        self.process.wait(timeout=3)


if __name__ == "__main__":
    unittest.main()
