"""Public provider credential logout persistence checks."""

import base64
import hashlib
import http.server
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

HASHES = {
    "OPENCODE_TEST_LOGOUT_CASES": "d2c567ea5f88c4061753295e1ead4856f9e62720f0288cfeaec744dcc911f822",
    "OPENCODE_TEST_REFRESH_PLUGIN": "5bc0fd9c4dab6cbb1d746d7452e7ed01b563935f68b9b28b267c38dbb8a8ea8a",
    "OPENCODE_TEST_TOKEN_CONSUMER": "b55629dcd9aa4518d31ed50680b1f52389a8cd03764b0cfac878e2e610e08686",
}
TOKENS = ("synthetic-access-a", "synthetic-refresh-a",
          "synthetic-access-b", "synthetic-refresh-b",
          "synthetic-access-c", "synthetic-refresh-c")
PORT = 49377


class ModelReceiver(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.tcp_count = 0
        self.http_count = 0
        self.active = 0
        self.unexpected = 0
        self.records = []
        self.responses = []
        self.expected_responses = []
        super().__init__(("127.0.0.1", PORT), ModelHandler)

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(1)
        with self.lock:
            self.tcp_count += 1
        return sock, address


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def unexpected_request(self):
        with self.server.lock:
            self.server.http_count += 1
            self.server.unexpected += 1
        self.send_error(405)

    do_GET = unexpected_request
    do_PUT = unexpected_request
    do_PATCH = unexpected_request
    do_DELETE = unexpected_request
    do_OPTIONS = unexpected_request
    do_HEAD = unexpected_request
    do_TRACE = unexpected_request
    do_CONNECT = unexpected_request

    def do_POST(self):
        with self.server.lock:
            self.server.http_count += 1
            self.server.active += 1
        try:
            self.respond_post()
        finally:
            with self.server.lock:
                self.server.active -= 1

    def respond_post(self):
        raw_body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = json.loads(raw_body)
        auth_values = self.headers.get_all("Authorization") or []
        auth = auth_values[0] if len(auth_values) == 1 else ""
        non_auth = self.path + "\n" + "\n".join(
            value for name, value in self.headers.items() if name.lower() != "authorization"
        ) + "\n" + raw_body.decode("utf-8", errors="replace")
        with self.server.lock:
            index = len(self.server.records)
            text = self.server.responses[index] if index < len(self.server.responses) else "UNEXPECTED"
            expected_text = self.server.expected_responses[index] if index < len(self.server.expected_responses) else None
            record = {
                "path_ok": self.path == "/v1/chat/completions",
                "model_ok": body.get("model") == "token-model",
                "auth_count": len(auth_values),
                "absent": len(auth_values) == 0,
                "matches_a": auth == "Bearer synthetic-access-a",
                "matches_b": auth == "Bearer synthetic-access-b",
                "matches_c": auth == "Bearer synthetic-access-c",
                "others_clean": not any(token in non_auth for token in TOKENS),
                "response_matches_fixture": text == expected_text,
                "completed": threading.Event(),
            }
            self.server.records.append(record)
        chunks = [
            {"id": "m5-provider-logout", "object": "chat.completion.chunk", "created": 1,
             "model": body.get("model"),
             "choices": [{"index": 0, "delta": {"role": "assistant", "content": text},
                          "finish_reason": None}]},
            {"id": "m5-provider-logout", "object": "chat.completion.chunk", "created": 1,
             "model": body.get("model"), "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ]
        payload = b"".join(b"data: " + json.dumps(chunk).encode() + b"\n\n" for chunk in chunks)
        payload += b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        record["completed"].set()


class ProviderLogoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-provider-logout-")
        self.area = Path(self.temp.name).resolve()
        self.profile = self.make_profile()
        self.product = None
        self.process_threads = []
        self.output_lines = []
        self.output_lock = threading.Lock()
        self.output_queue = queue.Queue()
        self.receiver = None
        self.receiver_thread = None
        self.event_response = None
        self.event_thread = None
        self.event_queue = queue.Queue()
        self.event_closing = False
        self.event_errors = []
        self.event_lock = threading.Lock()
        self.observed_events = []

    def make_profile(self):
        root = (self.area / "ROOT").resolve()
        ctl = self.area / "control"
        result = {"root": root, "ctl": ctl, "db": ctl / "logout.sqlite",
                  "home": ctl / "home", "tmp": ctl / "tmp",
                  "config": ctl / "xdg-config", "data": ctl / "xdg-data",
                  "cache": ctl / "xdg-cache", "state": ctl / "xdg-state",
                  "empty": ctl / "EMPTY_DIR", "plugins": ctl / "plugins"}
        for key, path in result.items():
            if key != "db":
                path.mkdir(parents=True, exist_ok=True)
        return result

    def tearDown(self):
        if self.product is not None:
            process = self.product["process"]
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        if self.event_response is not None:
            self.event_response.close()
        for thread in self.process_threads + ([self.event_thread] if self.event_thread else []):
            thread.join(timeout=2)
        if self.receiver is not None:
            self.receiver.shutdown()
            self.receiver.server_close()
        if self.receiver_thread is not None:
            self.receiver_thread.join(timeout=3)
        self.temp.cleanup()

    def required_file(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        path = Path(value)
        self.assertTrue(path.is_file(), name + " must be a file")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), HASHES[name],
                         name + " SHA-256 mismatch")
        return path

    def required_dir(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        self.assertTrue(Path(value).is_dir(), name + " must be a directory")
        return value

    def fixture(self):
        value = json.loads(self.required_file("OPENCODE_TEST_LOGOUT_CASES").read_bytes())
        self.assertEqual([phase.get("phase") for phase in value.get("phases", [])], ["A", "B", "C"],
                         "public phase sequence")
        return value

    def prepare_plugins(self):
        self.sources = {
            "OPENCODE_TEST_REFRESH_PLUGIN": self.required_file("OPENCODE_TEST_REFRESH_PLUGIN"),
            "OPENCODE_TEST_TOKEN_CONSUMER": self.required_file("OPENCODE_TEST_TOKEN_CONSUMER"),
        }
        node_modules = self.profile["plugins"] / "node_modules"
        scoped = node_modules / "@opencode"
        scoped.mkdir(parents=True)
        (scoped / "plugin").symlink_to(self.required_dir("OPENCODE_TEST_PLUGIN_ROOT"),
                                       target_is_directory=True)
        (node_modules / "effect").symlink_to(self.required_dir("OPENCODE_TEST_EFFECT_ROOT"),
                                             target_is_directory=True)
        targets = {
            "OPENCODE_TEST_REFRESH_PLUGIN": self.profile["plugins"] / "refresh.ts",
            "OPENCODE_TEST_TOKEN_CONSUMER": self.profile["plugins"] / "token_consumer.ts",
        }
        self.loaded = {}
        for name, target in targets.items():
            shutil.copyfile(self.sources[name], target)
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), HASHES[name],
                             name + " loaded copy SHA-256 mismatch")
            self.loaded[name] = target
        return self.loaded

    def start_receiver(self):
        self.receiver = ModelReceiver()
        self.receiver_thread = threading.Thread(target=self.receiver.serve_forever, daemon=True)
        self.receiver_thread.start()

    def read_pipe(self, stream, label, current, destination):
        for line in stream:
            with self.output_lock:
                self.output_lines.append(line)
                current.append(line)
            destination.put((label, line))
        destination.put((label, None))

    def start_server(self, database):
        self.output_queue = queue.Queue()
        self.event_queue = queue.Queue()
        self.event_errors = []
        self.event_closing = False
        self.event_response = None
        self.event_thread = None
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        for name in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST"):
            value = os.environ.get(name)
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.profile["home"]),
            "XDG_CONFIG_HOME": str(self.profile["config"]),
            "XDG_DATA_HOME": str(self.profile["data"]),
            "XDG_CACHE_HOME": str(self.profile["cache"]),
            "XDG_STATE_HOME": str(self.profile["state"]),
            "TMPDIR": str(self.profile["tmp"]),
            "OPENCODE_RUST_HTTP_TOKEN": token,
            "OPENCODE_TEST_PLUGIN_ROOT": self.required_dir("OPENCODE_TEST_PLUGIN_ROOT"),
            "OPENCODE_TEST_EFFECT_ROOT": self.required_dir("OPENCODE_TEST_EFFECT_ROOT"),
        }
        command = [
            os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(database),
            "--directory", str(self.profile["root"]), "--base-url", "http://127.0.0.1:49377/v1",
            "--model", "token-model", "--bun", os.environ["OPENCODE_BUN"],
            "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", "--step-accounting", "logical",
            "--instructions", "v2", "--instruction-config", str(self.profile["empty"]),
            "--tool-policy", "none", "--timeout-ms", "15000", "--max-steps", "1",
            "--tui-compat", "on", "--plugin-mode", "effect",
        ]
        for plugin in self.loaded.values():
            command.extend(("--plugin", str(plugin)))
        process = subprocess.Popen(command, cwd=self.profile["root"], env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.product = {"process": process, "token": token, "database": database}
        current = []
        for label, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
            thread = threading.Thread(target=self.read_pipe,
                                      args=(stream, label, current, self.output_queue), daemon=True)
            thread.start()
            self.process_threads.append(thread)
        self.product["output"] = current
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            try:
                label, line = self.output_queue.get(timeout=max(0.01, deadline-time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("ready exceeded 70 seconds") from error
            if label != "stdout":
                continue
            if line is None:
                self.fail("stdout reached EOF before ready")
            try:
                ready = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ready.get("event") == "ready":
                self.base_url = ready["url"].rstrip("/")
                self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
                return
        self.fail("ready exceeded 70 seconds")

    def http(self, method, path, body=None, bearer=False, timeout=10, accept=None):
        headers = {"Authorization": "Bearer " + self.product["token"] if bearer else self.basic}
        if accept:
            headers["Accept"] = accept
        payload = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base_url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                value = json.loads(raw) if raw else None
                self.assert_no_tokens(raw, "HTTP response")
                return response.status, raw, value
        except urllib.error.HTTPError as error:
            raw = error.read()
            value = json.loads(raw) if raw else None
            self.assert_no_tokens(raw, "HTTP error response")
            return error.code, raw, value

    def assert_no_tokens(self, value, category):
        raw = value if isinstance(value, bytes) else str(value).encode("utf-8", errors="replace")
        self.assertFalse(any(token.encode() in raw for token in TOKENS),
                         category + " exposed synthetic credentials")

    def data(self, value):
        return value.get("data", value) if isinstance(value, dict) else value

    def compare(self, expected, actual, case, field):
        def diff(left, right, path):
            if type(left) is not type(right):
                return path, "type"
            if isinstance(left, dict):
                if set(left) != set(right):
                    return path, "shape"
                for key in left:
                    found = diff(left[key], right[key], path + "." + str(key))
                    if found:
                        return found
                return None
            if isinstance(left, list):
                if len(left) != len(right):
                    return path, "length"
                for index, (a, b) in enumerate(zip(left, right)):
                    found = diff(a, b, path + "[" + str(index) + "]")
                    if found:
                        return found
                return None
            return None if left == right else (path, "value")
        found = diff(expected, actual, field)
        if found:
            self.fail(case + " mismatch at " + found[0] + " (" + found[1] + ")")

    def substitute(self, value, ids):
        if isinstance(value, dict):
            return {key: self.substitute(item, ids) for key, item in value.items()}
        if isinstance(value, list):
            return [self.substitute(item, ids) for item in value]
        if isinstance(value, str):
            for marker, identifier in ids.items():
                value = value.replace(marker, identifier)
        return value

    def location_query(self):
        return urllib.parse.urlencode({"location[directory]": str(self.profile["root"])})

    def integration(self):
        status, _raw, response = self.http("GET", "/api/integration/fixture-login")
        self.assertEqual(status, 200, "integration GET failed")
        return self.data(response)

    def wait_integration(self, expected, label, ids=None):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status, _raw, response = self.http("GET", "/api/integration/fixture-login",
                                                timeout=min(10, deadline-time.monotonic()))
            if status == 200:
                value = self.data(response)
                self.compare(self.substitute(expected, ids or {}), value, label, "integration")
                return value
            self.assertEqual(status, 404, label + " unexpected integration status")
            time.sleep(min(0.05, max(0, deadline-time.monotonic())))
        self.fail(label + " integration registration exceeded ten seconds")

    def login(self, operation):
        path = "/api/integration/fixture-login/connect/oauth"
        label = "Test valid" if operation["code"] == "valid" else "Test expired"
        status, _raw, response = self.http("POST", path,
                                           {"methodID": "fixture-code", "label": label})
        self.assertEqual(status, 200, "OAuth connection start failed")
        connect = self.data(response)
        self.assertTrue(isinstance(connect, dict), "OAuth connect response shape")
        self.assertEqual(connect.get("mode"), operation["mode"], "OAuth connection mode")
        attempt = connect.get("attemptID")
        self.assertTrue(isinstance(attempt, str) and attempt, "OAuth attempt ID missing")
        attempt_path = path + "/" + urllib.parse.quote(attempt, safe="")
        status, raw, _complete = self.http("POST", attempt_path + "/complete",
                                           {"code": operation["code"]})
        self.assertEqual(status, operation["complete"], "OAuth completion status")
        self.assertEqual(raw, b"", "OAuth completion response body")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status, _raw, current = self.http("GET", attempt_path,
                                              timeout=min(10, deadline-time.monotonic()))
            self.assertEqual(status, 200, "OAuth attempt GET failed")
            if self.data(current).get("status") == operation["status"]:
                break
            time.sleep(min(0.05, max(0, deadline-time.monotonic())))
        else:
            self.fail("OAuth attempt did not complete in ten seconds")
        current_connections = self.integration().get("connections")
        connection = next((entry for entry in current_connections if entry.get("label") == label), None)
        self.assertTrue(isinstance(connection, dict), "OAuth connection missing")
        self.assertEqual(connection.get("method"), "oauth", "OAuth connection method")
        return connection.get("id")

    def marker_events(self):
        path = self.profile["root"] / "refresh-events.jsonl"
        if not path.exists():
            return []
        raw = path.read_bytes()
        self.assert_no_tokens(raw, "refresh marker")
        return [json.loads(line).get("event") for line in raw.splitlines() if line]

    def start_events(self):
        request = urllib.request.Request(self.base_url + "/api/event",
                                         headers={"Authorization": self.basic, "Accept": "text/event-stream"})
        self.event_response = urllib.request.urlopen(request, timeout=10)
        self.assertEqual(self.event_response.status, 200, "SSE status")
        self.event_thread = threading.Thread(target=self.read_events, daemon=True)
        self.event_thread.start()

    def read_events(self):
        pending = []
        try:
            for raw in self.event_response:
                self.assert_no_tokens(raw, "SSE event")
                line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
                if line.startswith(":"):
                    continue
                if not line:
                    if pending:
                        try:
                            self.event_queue.put(json.loads("\n".join(pending)))
                        except json.JSONDecodeError:
                            self.event_queue.put({"malformed": True})
                        pending = []
                elif line.startswith("data:"):
                    pending.append(line[5:].lstrip())
        except AssertionError:
            with self.event_lock:
                self.event_errors.append("validation-error")
        except BaseException:
            with self.event_lock:
                self.event_errors.append("close-interrupted" if self.event_closing else "read-error")
        finally:
            self.event_queue.put(None)

    def wait_success(self, session_id, deadline):
        while time.monotonic() < deadline:
            try:
                event = self.event_queue.get(timeout=min(10, deadline-time.monotonic()))
            except queue.Empty:
                continue
            if event is None:
                self.fail("SSE reached EOF before completion")
            if event.get("malformed"):
                self.fail("malformed SSE frame")
            self.observed_events.append(event)
            data = event.get("data") if isinstance(event.get("data"), dict) else {}
            if event.get("type") == "session.execution.succeeded" and data.get("sessionID") == session_id:
                return
        self.fail("successful SSE exceeded execution watchdog")

    def stop_events(self):
        if self.event_response is not None:
            self.event_closing = True
            self.event_response.close()
            self.event_response = None
        if self.event_thread is not None:
            self.event_thread.join(timeout=2)
            self.assertFalse(self.event_thread.is_alive(), "SSE reader did not stop")
        with self.event_lock:
            self.assertTrue(all(error == "close-interrupted" for error in self.event_errors),
                            "SSE reader failed unexpectedly")
        while True:
            try:
                event = self.event_queue.get_nowait()
            except queue.Empty:
                break
            if event is None:
                break
            if event.get("malformed"):
                self.fail("malformed SSE frame")
            self.observed_events.append(event)

    def session(self, phase):
        session_id = "logout-session-" + phase
        title = "Logout phase " + phase
        body = {"id": session_id, "title": title,
                "location": {"directory": str(self.profile["root"])}}
        status, _raw, response = self.http("POST", "/api/session", body)
        self.assertEqual(status, 200, "Session creation failed")
        self.assertEqual(self.data(response).get("id"), session_id, "Session ID")
        self.check_session(session_id, title)
        return session_id, title

    def check_session(self, session_id, title, timeout=10):
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "?" + self.location_query()
        status, _raw, response = self.http("GET", path, timeout=timeout)
        self.assertEqual(status, 200, "Session GET failed")
        session = self.data(response)
        self.assertEqual(session.get("id"), session_id, "Session identity")
        self.assertEqual(session.get("title"), title, "Session title")
        self.assertEqual(session.get("location", {}).get("directory"), str(self.profile["root"]),
                         "Session location")

    def wait_active(self, deadline):
        path = "/api/session/active?" + self.location_query()
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.http("GET", path, timeout=min(10, remaining))
            self.assertEqual(status, 200, "active-session GET failed")
            if self.data(response) == {}:
                return self.data(response)
            time.sleep(min(0.03, max(0, deadline-time.monotonic())))
        self.fail("active sessions did not become empty")

    def history_and_inbox(self, session_id, title, expected_messages, deadline):
        remaining = max(0, deadline - time.monotonic())
        self.assertGreater(remaining, 0, "execution watchdog expired before history")
        self.check_session(session_id, title, timeout=min(10, remaining))
        sid = urllib.parse.quote(session_id, safe="")
        query = self.location_query()
        history_path = "/api/session/" + sid + "/message?order=asc&limit=100&" + query
        remaining = max(0, deadline - time.monotonic())
        self.assertGreater(remaining, 0, "execution watchdog expired before history")
        status, _raw, response = self.http("GET", history_path, timeout=min(10, remaining))
        self.assertEqual(status, 200, "Session history GET failed")
        entries = self.data(response)
        projected = []
        for entry in entries:
            if entry.get("type") == "user":
                projected.append({"type": "user", "text": entry.get("text")})
            elif entry.get("type") == "assistant":
                projected.append({"type": "assistant", "content": entry.get("content"),
                                  "finish": entry.get("finish")})
        self.compare(expected_messages, projected, session_id, "history")
        inbox_path = "/api/session/" + sid + "/inbox?" + query
        remaining = max(0, deadline - time.monotonic())
        self.assertGreater(remaining, 0, "execution watchdog expired before inbox")
        inbox_status, _inbox_raw, inbox = self.http("GET", inbox_path, timeout=min(10, remaining))
        self.assertEqual(inbox_status, 200, "Session inbox GET failed")
        self.compare([], self.data(inbox), session_id, "inbox")

    def prompt(self, phase, session_id, title, operation, accumulated, request_index):
        deadline = time.monotonic() + 35
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt?" + self.location_query()
        status, _raw, response = self.http("POST", path, {"text": operation["input"]})
        self.assertEqual(status, 200, "prompt admission failed")
        item_id = self.data(response).get("id")
        self.assertTrue(isinstance(item_id, str) and item_id, "prompt item ID missing")
        self.prompt_ids.append(item_id)
        self.wait_success(session_id, deadline)
        self.compare(operation["active"], self.wait_active(deadline), phase, "active")
        messages = accumulated + [
            {"type": "user", "text": operation["input"]},
            {"type": "assistant", "content": [{"type": "text", "text": operation["reply"]}],
             "finish": "stop"},
        ]
        self.history_and_inbox(session_id, title, messages, deadline)
        self.assert_request(operation, request_index, phase)
        return item_id, messages

    def marker_and_connections(self, expected_events, expected_connections, ids, label):
        self.compare(expected_events, self.marker_events(), label, "marker events")
        self.compare(self.substitute(expected_connections, ids),
                     self.integration().get("connections"), label, "connections")

    def assert_request(self, operation, request_index, phase):
        with self.receiver.lock:
            self.assertEqual(self.receiver.tcp_count, request_index + 1, phase + " TCP total")
            self.assertEqual(self.receiver.http_count, request_index + 1, phase + " HTTP total")
            self.assertEqual(self.receiver.unexpected, 0, phase + " unexpected HTTP methods")
            self.assertEqual(len(self.receiver.records), request_index + 1, phase + " receiver records")
            record = self.receiver.records[request_index]
        expected = operation["requests"]
        self.assertEqual(len(expected), 1, phase + " fixture request record count")
        projected = {key: value for key, value in expected[0].items() if key != "response"}
        self.compare([projected], [self.project_request(record)], phase, "requests")
        self.assertTrue(record["response_matches_fixture"], phase + " receiver response selection")
        self.assertTrue(record["completed"].is_set(), phase + " response completion")

    def project_request(self, record):
        return {
            "path": "/v1/chat/completions" if record["path_ok"] else "invalid",
            "model": "token-model" if record["model_ok"] else "invalid",
            "auth_count": record["auth_count"],
            "absent": record["absent"],
            "matches": {"a": record["matches_a"], "b": record["matches_b"], "c": record["matches_c"]},
            "others_clean": record["others_clean"],
        }

    def delete_connection(self, operation, identifier, expected_connections, ids, phase):
        path = "/api/credential/" + urllib.parse.quote(identifier, safe="")
        status, raw, _response = self.http("DELETE", path)
        self.assertEqual(status, operation["first"], phase + " first DELETE status")
        self.assertEqual(raw, b"", phase + " first DELETE body")
        final_connections = None
        for index, expected in enumerate(operation["reads"]):
            final_connections = self.integration().get("connections")
            self.compare(self.substitute(expected, ids), final_connections,
                         phase, "connections read " + str(index + 1))
        self.assertEqual(len(operation["reads"]), 2, phase + " public connection read count")
        repeat_status, repeat_raw, _repeat = self.http("DELETE", path)
        self.assertEqual(repeat_status, operation["second"], phase + " repeated DELETE status")
        self.assertEqual(repeat_raw, b"", phase + " repeated DELETE body")
        final_connections = self.integration().get("connections")
        self.compare(self.substitute(operation["connections"], ids), final_connections,
                     phase, "connections after DELETE")
        self.compare(operation["events"], self.marker_events(), phase, "events after DELETE")
        self.compare(self.substitute(expected_connections, ids), self.integration().get("connections"),
                     phase, "phase connection state")

    def bridge_paths(self):
        return set(self.profile["tmp"].glob("opencode-rust-bridge-*"))

    def close_server(self):
        process = self.product["process"]
        self.assertIsNone(process.poll(), "server exited before close")
        before = self.bridge_paths()
        self.assertTrue(before, "bridge profile not observed before close")
        started = time.monotonic()
        status, _raw, response = self.http("POST", "/experimental/m2/command",
                                           {"id": "close", "op": "close"}, bearer=True)
        self.assertEqual(status, 200, "M2 close request failed")
        self.assertEqual(response.get("id"), "close", "M2 close response ID")
        self.assertIs(response.get("ok"), True, "M2 close failed")
        self.assertIn("result", response, "M2 close result field")
        self.assertIsNone(response["result"], "M2 close result")
        deadline = started + 10
        try:
            exit_code = process.wait(timeout=max(0, deadline-time.monotonic()))
        except subprocess.TimeoutExpired:
            self.fail("close exceeded ten seconds")
        self.assertEqual(exit_code, 0, "server exit code")
        for thread in self.process_threads:
            thread.join(timeout=max(0, deadline-time.monotonic()))
            self.assertFalse(thread.is_alive(), "stdout/stderr did not reach EOF")
        if self.event_response is not None:
            self.stop_events()
        while any(path.exists() or path.is_symlink() for path in before) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(any(path.exists() or path.is_symlink() for path in before),
                         "bridge profile path or symlink remained")
        self.assertFalse(self.bridge_paths(), "new bridge profile path remained")
        self.assertLessEqual(time.monotonic()-started, 10, "close and cleanup exceeded ten seconds")
        while time.monotonic() < deadline:
            with self.receiver.lock:
                handlers_active = self.receiver.active
            if not handlers_active:
                break
            time.sleep(0.01)
        with self.receiver.lock:
            self.assertEqual(self.receiver.active, 0, "model receiver handlers remained active")
            snapshot = (self.receiver.tcp_count, self.receiver.http_count, self.receiver.unexpected,
                        len(self.receiver.records))
        time.sleep(min(0.03, max(0, deadline-time.monotonic())))
        with self.receiver.lock:
            self.assertEqual((self.receiver.tcp_count, self.receiver.http_count,
                              self.receiver.unexpected, len(self.receiver.records)), snapshot,
                             "model request arrived after close")
        for line in self.product["output"]:
            self.assert_no_tokens(line, "server stdout/stderr")
        for name, source in self.sources.items():
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), HASHES[name],
                             name + " source changed")
        for name, loaded in self.loaded.items():
            self.assertEqual(hashlib.sha256(loaded.read_bytes()).hexdigest(), HASHES[name],
                             name + " loaded copy changed")
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None and not stream.closed:
                stream.close()
        return snapshot

    def run_phase_start(self, phase, ids=None):
        self.start_server(self.profile["db"])
        self.wait_integration(phase["initial"], phase["phase"], ids)
        self.compare(phase["events_before"], self.marker_events(), phase["phase"], "events_before")

    def run_prompt_operation(self, phase, session_id, title, operation, ids, accumulated, request_index):
        self.marker_and_connections(operation["events_before"], operation["connections_before"], ids,
                                    phase["phase"] + " prompt before")
        item_id, messages = self.prompt(phase["phase"], session_id, title,
                                        operation, accumulated, request_index)
        self.assertTrue(item_id, phase["phase"] + " accepted prompt ID")
        self.marker_and_connections(operation["events"], operation["connections"], ids,
                                    phase["phase"] + " prompt after")
        return messages

    def run_phase_a(self, phase):
        self.run_phase_start(phase)
        ids = {}
        marker_state = phase["events_before"]
        for operation in phase["operations"][:2]:
            connection_id = self.login(operation)
            self.assertTrue(isinstance(connection_id, str) and connection_id, "OAuth connection ID missing")
            if operation["code"] == "valid":
                ids["$ID1"] = connection_id
            else:
                ids["$ID2"] = connection_id
            expected_connections = self.substitute(operation["connections"], ids)
            self.compare(expected_connections, self.integration().get("connections"),
                         "phase A login", "connections")
            marker_state = operation["events"]
            self.compare(marker_state, self.marker_events(), "phase A login", "events")
        self.assertTrue(ids.get("$ID1") and ids.get("$ID2") and ids["$ID1"] != ids["$ID2"],
                        "A connection IDs were not distinct")
        session_id, title = self.session("A")
        self.start_events()
        operation = phase["operations"][2]
        self.run_prompt_operation(phase, session_id, title, operation, ids, [], 0)
        marker_state = operation["events"]
        self.stop_events()
        self.close_server()
        return ids, marker_state

    def run_control_database(self, phase, events):
        separate_db = self.profile["ctl"] / "isolated.sqlite"
        self.start_server(separate_db)
        self.wait_integration(phase["initial"], "isolated database")
        self.compare([], self.integration().get("connections"), "isolated database", "connections")
        self.compare(events, self.marker_events(), "isolated database", "events")
        self.close_server()
        with self.receiver.lock:
            self.assertEqual((self.receiver.tcp_count, self.receiver.http_count, self.receiver.unexpected,
                              len(self.receiver.records)), (1, 1, 0, 1),
                             "isolated database generated model traffic")

    def run_phase_b(self, phase, ids):
        self.run_phase_start(phase, ids)
        self.compare(self.substitute(phase["initial"]["connections"], ids),
                     self.integration().get("connections"), "phase B", "persisted connections")
        self.start_events()
        session_id, title = self.session("B")
        history = []
        current_connections = phase["initial"]["connections"]
        request_index = 1
        for operation in phase["operations"]:
            if operation["name"] == "prompt":
                history = self.run_prompt_operation(phase, session_id, title, operation, ids,
                                                    history, request_index)
                request_index += 1
                current_connections = operation["connections"]
                continue
            self.compare(self.substitute(current_connections, ids), self.integration().get("connections"),
                         "phase B DELETE", "connections_before")
            identifier = ids["$ID2"] if operation["id"] == "$ID2" else ids["$ID1"]
            self.delete_connection(operation, identifier, operation["connections"], ids,
                                   "phase B DELETE")
            self.compare(operation["events"], self.marker_events(), "phase B DELETE", "events")
            current_connections = operation["connections"]
        self.stop_events()
        self.close_server()
        self.compare(phase["events_before"], self.marker_events(), "phase B", "final events")
        return history

    def run_phase_c(self, phase, ids):
        self.run_phase_start(phase)
        self.compare([], self.integration().get("connections"), "phase C", "connections")
        self.start_events()
        session_id, title = self.session("C")
        operation = phase["operations"][0]
        self.run_prompt_operation(phase, session_id, title, operation, ids, [], 4)
        self.stop_events()
        self.close_server()
        self.compare(phase["events_before"], self.marker_events(), "phase C", "final events")

    def test_logout_persists_and_revokes_between_restarts(self):
        fixture = self.fixture()
        self.loaded = self.prepare_plugins()
        self.start_receiver()
        self.prompt_ids = []
        with self.receiver.lock:
            prompt_operations = [operation for phase in fixture["phases"]
                                 for operation in phase["operations"] if operation["name"] == "prompt"]
            self.receiver.responses = [operation["reply"] for operation in prompt_operations]
            self.receiver.expected_responses = [operation["requests"][0]["response"]
                                                for operation in prompt_operations]
        phase_a, phase_b, phase_c = fixture["phases"]
        ids, events = self.run_phase_a(phase_a)
        self.run_control_database(phase_c, events)
        self.run_phase_b(phase_b, ids)
        self.run_phase_c(phase_c, ids)
        with self.receiver.lock:
            self.assertEqual((self.receiver.tcp_count, self.receiver.http_count, self.receiver.unexpected),
                             (5, 5, 0), "five prompt request totals")
            self.assertEqual(len(self.receiver.records), 5, "five receiver result records")
        terminal_events = [event for event in self.observed_events
                           if event.get("type") == "session.execution.succeeded"]
        self.assertEqual(len(terminal_events), 5, "successful SSE count")
        self.assertEqual(len(self.prompt_ids), 5, "accepted prompt IDs")
        counts = {session_id: sum(1 for event in terminal_events
                                  if isinstance(event.get("data"), dict)
                                  and event["data"].get("sessionID") == session_id)
                  for session_id in ("logout-session-A", "logout-session-B", "logout-session-C")}
        self.compare({"logout-session-A": 1, "logout-session-B": 3, "logout-session-C": 1},
                     counts, "SSE", "per-session terminal counts")


if __name__ == "__main__":
    unittest.main()
