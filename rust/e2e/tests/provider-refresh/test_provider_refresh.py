"""Public provider credential refresh and routing checks."""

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


FILE_HASHES = {
    "OPENCODE_TEST_REFRESH_PLUGIN": "5bc0fd9c4dab6cbb1d746d7452e7ed01b563935f68b9b28b267c38dbb8a8ea8a",
    "OPENCODE_TEST_TOKEN_CONSUMER": "b55629dcd9aa4518d31ed50680b1f52389a8cd03764b0cfac878e2e610e08686",
    "OPENCODE_TEST_REFRESH_CASES": "c47db1270faf7bc02bccd39bc0dee8c800cacac3e3d7ab6ea73cc64dbc7431d7",
}
SYNTHETIC_TOKENS = (
    "synthetic-access-a", "synthetic-refresh-a",
    "synthetic-access-b", "synthetic-refresh-b",
    "synthetic-access-c", "synthetic-refresh-c",
)
MODEL_PORT = 49377


class ModelReceiver(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.active_handlers = 0
        self.records = []
        self.responses = ["RESULT_1", "RESULT_2", "RESULT_3"]
        super().__init__(("127.0.0.1", MODEL_PORT), ModelHandler)


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        with self.server.lock:
            self.server.active_handlers += 1
        try:
            self.handle_post()
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1

    def handle_post(self):
        raw_body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = json.loads(raw_body)
        auth_values = self.headers.get_all("Authorization") or []
        auth = auth_values[0] if len(auth_values) == 1 else ""
        model = body.get("model")
        non_auth_material = self.path + "\n" + "\n".join(
            value for name, value in self.headers.items() if name.lower() != "authorization"
        ) + "\n" + raw_body.decode("utf-8", errors="replace")
        with self.server.lock:
            index = len(self.server.records)
            response_text = self.server.responses[index] if index < len(self.server.responses) else "UNEXPECTED"
            record = {
                "path_ok": self.path == "/v1/chat/completions",
                "model_ok": model == "token-model",
                "auth_count": len(auth_values),
                "matches_a": auth == "Bearer synthetic-access-a",
                "matches_b": auth == "Bearer synthetic-access-b",
                "matches_c": auth == "Bearer synthetic-access-c",
                "others_clean": not any(token in non_auth_material for token in SYNTHETIC_TOKENS),
                "completed": threading.Event(),
            }
            self.server.records.append(record)
        chunks = [
            {"id": "m5-provider-refresh", "object": "chat.completion.chunk", "created": 1,
             "model": model, "choices": [{"index": 0, "delta": {"role": "assistant", "content": response_text},
                                              "finish_reason": None}]},
            {"id": "m5-provider-refresh", "object": "chat.completion.chunk", "created": 1,
             "model": model, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ]
        payload = b"".join(b"data: " + json.dumps(chunk).encode("utf-8") + b"\n\n" for chunk in chunks)
        payload += b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        record["completed"].set()


class ProviderRefreshTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-provider-refresh-")
        self.area = Path(self.temp.name).resolve()
        self.product = None
        self.output_queue = queue.Queue()
        self.stdout_reader = None
        self.stderr_reader = None
        self.receiver = None
        self.receiver_thread = None
        self.event_response = None
        self.event_thread = None
        self.event_queue = queue.Queue()
        self.event_stream_closing = False
        self.event_errors = []
        self.event_error_lock = threading.Lock()
        self.execution_events = []
        self.output_lines = []
        self.output_lock = threading.Lock()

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
        for reader in (self.stdout_reader, self.stderr_reader, self.event_thread):
            if reader is not None:
                reader.join(timeout=2)
        if self.receiver is not None:
            self.receiver.shutdown()
            self.receiver.server_close()
        if self.receiver_thread is not None:
            self.receiver_thread.join(timeout=3)
        self.temp.cleanup()

    def absolute_input(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        path = Path(value)
        self.assertTrue(path.is_file(), name + " is not a regular file")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), FILE_HASHES[name],
                         name + " SHA-256 mismatch")
        return path

    def required_directory(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        self.assertTrue(Path(value).is_dir(), name + " must be a directory")
        return value

    def fixture(self):
        path = self.absolute_input("OPENCODE_TEST_REFRESH_CASES")
        value = json.loads(path.read_bytes())
        self.assertTrue(isinstance(value, dict) and len(value.get("cases", [])) == 3,
                        "public provider-refresh fixture shape mismatch")
        return value

    def make_profile(self):
        root = (self.area / "ROOT").resolve()
        control = self.area / "control"
        profile = {"root": root, "control": control, "db": control / "sessions.sqlite",
                   "home": control / "home", "tmp": control / "tmp",
                   "xdg_config": control / "xdg-config", "xdg_data": control / "xdg-data",
                   "xdg_cache": control / "xdg-cache", "xdg_state": control / "xdg-state",
                   "empty": control / "EMPTY_DIR", "plugins": control / "plugins"}
        for name, path in profile.items():
            if name != "db":
                path.mkdir(parents=True, exist_ok=True)
        return profile

    def prepare_plugins(self, profile):
        refresh = self.absolute_input("OPENCODE_TEST_REFRESH_PLUGIN")
        consumer = self.absolute_input("OPENCODE_TEST_TOKEN_CONSUMER")
        self.loaded_sources = {"OPENCODE_TEST_REFRESH_PLUGIN": refresh,
                               "OPENCODE_TEST_TOKEN_CONSUMER": consumer,
                               "OPENCODE_TEST_REFRESH_CASES": self.absolute_input("OPENCODE_TEST_REFRESH_CASES")}
        targets = {refresh: profile["plugins"] / "refresh.ts",
                   consumer: profile["plugins"] / "token_consumer.ts"}
        package_root = profile["plugins"] / "node_modules" / "@opencode"
        package_root.mkdir(parents=True, exist_ok=True)
        (package_root / "plugin").symlink_to(self.required_directory("OPENCODE_TEST_PLUGIN_ROOT"),
                                             target_is_directory=True)
        (profile["plugins"] / "node_modules" / "effect").symlink_to(
            self.required_directory("OPENCODE_TEST_EFFECT_ROOT"), target_is_directory=True)
        self.loaded_copies = {}
        for source, target in targets.items():
            shutil.copyfile(source, target)
            expected_name = "OPENCODE_TEST_REFRESH_PLUGIN" if source == refresh else "OPENCODE_TEST_TOKEN_CONSUMER"
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), FILE_HASHES[expected_name],
                             expected_name + " loaded copy SHA-256 mismatch")
            self.loaded_copies[expected_name] = target
        return targets

    def start_receiver(self):
        self.receiver = ModelReceiver()
        self.receiver_thread = threading.Thread(target=self.receiver.serve_forever, daemon=True)
        self.receiver_thread.start()

    def read_stream(self, stream, destination, name):
        for line in stream:
            with self.output_lock:
                self.output_lines.append(line)
            destination.put((name, line))
        destination.put((name, None))

    def start_product(self, profile, loaded_plugins):
        binary = Path(os.environ["OPENCODE_RUST_BIN"])
        bun = Path(os.environ["OPENCODE_BUN"])
        host = Path(os.environ["OPENCODE_BRIDGE_HOST"])
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(profile["home"]),
               "XDG_CONFIG_HOME": str(profile["xdg_config"]), "XDG_DATA_HOME": str(profile["xdg_data"]),
               "XDG_CACHE_HOME": str(profile["xdg_cache"]), "XDG_STATE_HOME": str(profile["xdg_state"]),
               "TMPDIR": str(profile["tmp"]), "OPENCODE_RUST_HTTP_TOKEN": token,
               "OPENCODE_TEST_PLUGIN_ROOT": self.required_directory("OPENCODE_TEST_PLUGIN_ROOT"),
               "OPENCODE_TEST_EFFECT_ROOT": self.required_directory("OPENCODE_TEST_EFFECT_ROOT")}
        command = [str(binary), "serve", "--db", str(profile["db"]), "--directory", str(profile["root"]),
                   "--base-url", "http://127.0.0.1:49377/v1", "--model", "token-model", "--bun", str(bun),
                   "--host", str(host), "--port", "0", "--step-accounting", "logical", "--instructions", "v2",
                   "--instruction-config", str(profile["empty"]), "--tool-policy", "none", "--timeout-ms", "15000",
                   "--max-steps", "1", "--tui-compat", "on", "--plugin-mode", "effect"]
        for plugin in loaded_plugins.values():
            command.extend(("--plugin", str(plugin)))
        process = subprocess.Popen(command, cwd=profile["root"], env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.product = {"process": process, "token": token, "profile": profile, "command": command}
        self.loaded_plugins = loaded_plugins
        self.stdout_reader = threading.Thread(target=self.read_stream,
                                              args=(process.stdout, self.output_queue, "stdout"), daemon=True)
        self.stderr_reader = threading.Thread(target=self.read_stream,
                                              args=(process.stderr, self.output_queue, "stderr"), daemon=True)
        self.stdout_reader.start()
        self.stderr_reader.start()
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            try:
                name, line = self.output_queue.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("server ready event exceeded 70 seconds") from error
            if line is None:
                if name == "stdout":
                    self.fail("server stdout reached EOF before ready")
                continue
            if name != "stdout":
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("event") == "ready":
                self.base_url = event["url"].rstrip("/")
                self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
                return
        self.fail("server ready event exceeded 70 seconds")

    def http(self, method, path, body=None, bearer=False, timeout=10):
        auth = "Bearer " + self.product["token"] if bearer else self.basic
        headers = {"Authorization": auth}
        payload = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base_url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                parsed = json.loads(raw) if raw else None
                self.assert_tokens_absent(raw, "HTTP response")
                return response.status, raw, parsed
        except urllib.error.HTTPError as error:
            raw = error.read()
            parsed = json.loads(raw) if raw else None
            self.assert_tokens_absent(raw, "HTTP error response")
            return error.code, raw, parsed

    def assert_tokens_absent(self, value, category):
        raw = value if isinstance(value, bytes) else str(value).encode("utf-8", errors="replace")
        self.assertFalse(any(token.encode() in raw for token in SYNTHETIC_TOKENS),
                         category + " exposed a synthetic credential")

    def data(self, response):
        return response.get("data", response) if isinstance(response, dict) else response

    def safe_compare(self, expected, actual, case_name, field):
        def mismatch(left, right, path):
            if type(left) is not type(right):
                return path, "type"
            if isinstance(left, dict):
                if set(left) != set(right):
                    return path, "shape"
                for key in left:
                    found = mismatch(left[key], right[key], path + "." + str(key))
                    if found:
                        return found
                return None
            if isinstance(left, list):
                if len(left) != len(right):
                    return path, "length"
                for index, (a, b) in enumerate(zip(left, right)):
                    found = mismatch(a, b, path + "[" + str(index) + "]")
                    if found:
                        return found
                return None
            return None if left == right else (path, "value")

        found = mismatch(expected, actual, field)
        if found:
            self.fail(case_name + " mismatch at " + found[0] + " (" + found[1] + ")")

    def login_connection(self, login):
        label = login["label"]
        code = login["code"]
        self.assertEqual(login.get("mode"), "code", "OAuth method mode")
        path = "/api/integration/fixture-login/connect/oauth"
        status, _raw, response = self.http("POST", path, {"methodID": "fixture-code", "label": label})
        self.assertEqual(status, 200, "OAuth connection start failed")
        connect = self.data(response)
        self.assertTrue(isinstance(connect, dict), "OAuth connect response shape")
        self.assertEqual(connect.get("mode"), login["mode"], "OAuth connect mode")
        attempt = connect.get("attemptID")
        self.assertTrue(isinstance(attempt, str) and attempt, "OAuth attempt ID missing")
        complete_path = path + "/" + urllib.parse.quote(attempt, safe="") + "/complete"
        complete_status, complete_raw, _complete = self.http("POST", complete_path, {"code": code})
        self.assertEqual(complete_status, login["completed"], "OAuth completion status")
        self.assertEqual(complete_raw, b"", "OAuth completion response body")
        attempt_path = path + "/" + urllib.parse.quote(attempt, safe="")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status, _raw, current = self.http("GET", attempt_path, timeout=min(10, deadline-time.monotonic()))
            self.assertEqual(status, 200, "OAuth attempt GET failed")
            if self.data(current).get("status") == login["status"]:
                break
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        else:
            self.fail("OAuth attempt did not complete in ten seconds")
        integration = self.data(self.http("GET", "/api/integration/fixture-login")[2])
        connections = integration.get("connections")
        self.assertTrue(isinstance(connections, list), "integration connections shape")
        connection = next((item for item in connections if item.get("label") == label), None)
        self.assertTrue(isinstance(connection, dict), "completed OAuth connection missing")
        self.assertEqual(connection.get("method"), "oauth", "OAuth connection method")
        return connection.get("id")

    def wait_integration(self, fixture):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.http("GET", "/api/integration/fixture-login",
                                                timeout=min(10, remaining))
            if status == 200:
                integration = self.data(response)
                self.safe_compare(fixture["initial"], integration, "initial", "integration")
                return integration
            self.assertEqual(status, 404, "unexpected integration lookup status")
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("fixture login integration did not register in ten seconds")

    def integration(self):
        status, _raw, response = self.http("GET", "/api/integration/fixture-login")
        self.assertEqual(status, 200, "integration GET failed")
        return self.data(response)

    def substitute_ids(self, value, ids):
        if isinstance(value, dict):
            return {key: self.substitute_ids(item, ids) for key, item in value.items()}
        if isinstance(value, list):
            return [self.substitute_ids(item, ids) for item in value]
        if isinstance(value, str):
            for marker, identifier in ids.items():
                value = value.replace(marker, identifier)
        return value

    def assert_connections(self, expected, ids, label):
        actual = self.integration().get("connections")
        self.safe_compare(self.substitute_ids(expected, ids), actual, label, "connections")

    def marker_events(self, root):
        path = root / "refresh-events.jsonl"
        if not path.exists():
            return []
        data = path.read_bytes()
        self.assert_tokens_absent(data, "refresh marker")
        return [json.loads(line) for line in data.splitlines() if line]

    def event_reader(self):
        data_lines = []
        try:
            for raw_line in self.event_response:
                self.assert_tokens_absent(raw_line, "SSE event")
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if line.startswith(":"):
                    continue
                if not line:
                    if data_lines:
                        payload = "\n".join(data_lines)
                        try:
                            self.event_queue.put(json.loads(payload))
                        except json.JSONDecodeError:
                            self.event_queue.put({"malformed": True})
                        data_lines = []
                    continue
                if line.startswith("data:"):
                    data_lines.append(line[5:].lstrip())
        except AssertionError:
            with self.event_error_lock:
                self.event_errors.append("event-validation-error")
        except BaseException:
            with self.event_error_lock:
                self.event_errors.append("close-interrupted-read" if self.event_stream_closing
                                         else "unexpected-read-error")
        finally:
            self.event_queue.put(None)

    def start_event_stream(self):
        request = urllib.request.Request(self.base_url + "/api/event",
                                         headers={"Authorization": self.basic,
                                                  "Accept": "text/event-stream"}, method="GET")
        self.event_response = urllib.request.urlopen(request, timeout=10)
        self.assertEqual(self.event_response.status, 200, "event stream HTTP status")
        self.event_thread = threading.Thread(target=self.event_reader, daemon=True)
        self.event_thread.start()

    def stop_event_stream(self):
        if self.event_response is not None:
            self.event_stream_closing = True
            self.event_response.close()
            self.event_response = None
        if self.event_thread is not None:
            self.event_thread.join(timeout=2)
            self.assertFalse(self.event_thread.is_alive(), "event reader did not stop after close")
        with self.event_error_lock:
            self.assertTrue(all(error == "close-interrupted-read" for error in self.event_errors),
                            "event reader failed unexpectedly")
        while True:
            try:
                event = self.event_queue.get_nowait()
            except queue.Empty:
                break
            if event is None:
                break
            if event.get("malformed"):
                self.fail("malformed public SSE event")
            self.execution_events.append(event)

    def wait_execution_succeeded(self, session_id, deadline):
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "execution watchdog expired")
            try:
                event = self.event_queue.get(timeout=min(remaining, 10))
            except queue.Empty:
                continue
            if event is None:
                self.fail("event stream reached EOF before execution success")
            if event.get("malformed"):
                self.fail("malformed public SSE event")
            self.execution_events.append(event)
            data = event.get("data") if isinstance(event.get("data"), dict) else {}
            if event.get("type") == "session.execution.succeeded" and data.get("sessionID") == session_id:
                return
        self.fail("execution success event exceeded 35 seconds")

    def m2(self, command_id, op, **fields):
        body = {"id": command_id, "op": op, **fields}
        status, _raw, response = self.http("POST", "/experimental/m2/command", body,
                                           bearer=True, timeout=10)
        self.assertEqual(status, 200, "M2 command failed")
        self.assertTrue(isinstance(response, dict), "M2 response shape")
        self.assertEqual(response.get("id"), command_id, "M2 response ID")
        self.assertIs(response.get("ok"), True, "M2 command did not succeed")
        self.assertIn("result", response, "M2 result field")
        return response.get("result")

    def create_session(self, root):
        body = {"id": "refresh-session", "title": "Refresh test", "location": {"directory": str(root)}}
        status, _raw, response = self.http("POST", "/api/session", body)
        self.assertEqual(status, 200, "Session creation failed")
        data = self.data(response)
        self.assertEqual(data.get("id"), "refresh-session", "Session ID")
        return data["id"]

    def assert_history(self, history, through, item_ids, fixture):
        self.assertTrue(isinstance(history, dict), "M2 history result shape")
        messages = history.get("messages")
        self.assertTrue(isinstance(messages, list), "M2 history messages shape")
        expected = []
        for index in range(through + 1):
            case = fixture["cases"][index]
            expected.extend((
                {"role": "user", "itemID": item_ids[index], "content": case["input"]},
                {"role": "assistant", "content": case["requests"][0]["response"]},
            ))
        actual = []
        for message in messages:
            if not isinstance(message, dict):
                continue
            if message.get("role") == "user":
                actual.append({"role": "user", "itemID": message.get("itemID"),
                               "content": message.get("content")})
            elif message.get("role") == "assistant":
                actual.append({"role": "assistant", "content": message.get("content")})
        self.safe_compare(expected, actual, fixture["cases"][through]["name"], "history.messages")
        last = history.get("lastExecution")
        self.assertTrue(isinstance(last, dict), "M2 history lastExecution shape")
        self.assertEqual(last.get("itemID"), item_ids[through], "lastExecution item ID")
        self.assertEqual(last.get("status"), "completed", "lastExecution status")
        self.assertIn("reason", last, "lastExecution reason field")
        self.assertIsNone(last.get("reason"), "lastExecution reason")
        self.assertEqual(last.get("steps"), 1, "lastExecution steps")
        self.assertEqual(history.get("inbox"), [], "M2 history inbox")

    def run_prompt(self, session_id, case_index, item_id, fixture, item_ids):
        case = fixture["cases"][case_index]
        deadline = time.monotonic() + 35
        result = self.m2("prompt-" + str(case_index + 1), "session.prompt", sessionID=session_id,
                         itemID=item_id, text=case["input"])
        self.assertTrue(isinstance(result, dict), "M2 prompt result shape")
        self.assertEqual(result.get("sessionID"), session_id, "M2 prompt Session ID")
        self.assertEqual(result.get("itemID"), item_id, "M2 prompt item ID")
        self.wait_execution_succeeded(session_id, deadline)
        idle = self.m2("idle-" + str(case_index + 1), "session.awaitIdle", sessionID=session_id)
        self.assertIsNone(idle, "M2 awaitIdle result")
        history = self.m2("history-" + str(case_index + 1), "session.history", sessionID=session_id)
        self.assert_history(history, case_index, item_ids, fixture)
        return history

    def bridge_paths(self, profile):
        return set(profile["tmp"].glob("opencode-rust-bridge-*"))

    def close_product(self, profile):
        process = self.product["process"]
        self.assertIsNone(process.poll(), "server exited before control close")
        before = self.bridge_paths(profile)
        self.assertTrue(before, "bridge profile was not observed before close")
        started = time.monotonic()
        close_result = self.m2("close", "close")
        self.assertIsNone(close_result, "M2 close result")
        deadline = started + 10
        remaining = max(0, deadline - time.monotonic())
        try:
            code = process.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            self.fail("server did not exit within close window")
        self.assertEqual(code, 0, "server exit code")
        if self.event_response is not None:
            self.stop_event_stream()
        self.stdout_reader.join(timeout=max(0, deadline - time.monotonic()))
        self.stderr_reader.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.stdout_reader.is_alive(), "stdout did not reach EOF")
        self.assertFalse(self.stderr_reader.is_alive(), "stderr did not reach EOF")
        if self.event_thread is not None:
            self.event_thread.join(timeout=max(0, deadline - time.monotonic()))
            self.assertFalse(self.event_thread.is_alive(), "event stream did not reach EOF")
        while any(path.exists() or path.is_symlink() for path in before) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(any(path.exists() or path.is_symlink() for path in before),
                         "bridge profile path or symlink remained after close")
        self.assertFalse(self.bridge_paths(profile), "new bridge profile path remained after close")
        self.assertLessEqual(time.monotonic() - started, 10, "close and cleanup exceeded ten seconds")
        while time.monotonic() < deadline:
            with self.receiver.lock:
                handlers_active = self.receiver.active_handlers
            if not handlers_active:
                break
            time.sleep(0.01)
        with self.receiver.lock:
            self.assertEqual(self.receiver.active_handlers, 0, "model receiver handlers remained active")
            final_records = list(self.receiver.records)
        time.sleep(min(0.03, max(0, deadline - time.monotonic())))
        with self.receiver.lock:
            self.assertEqual(len(self.receiver.records), len(final_records), "model request arrived after close")
        for raw in self.output_lines:
            self.assert_tokens_absent(raw, "server stdout/stderr")
        for name, source in self.loaded_sources.items():
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), FILE_HASHES[name],
                             name + " source changed during execution")
        for name, loaded in self.loaded_copies.items():
            self.assertEqual(hashlib.sha256(loaded.read_bytes()).hexdigest(), FILE_HASHES[name],
                             name + " loaded copy changed during execution")
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None and not stream.closed:
                stream.close()
        return final_records

    def test_oauth_refresh_reuses_and_replaces_connection(self):
        fixture = self.fixture()
        profile = self.make_profile()
        loaded_plugins = self.prepare_plugins(profile)
        self.start_receiver()
        self.start_product(profile, loaded_plugins)
        integration = self.wait_integration(fixture)
        self.assertEqual(integration.get("methods"), fixture["initial"]["methods"],
                         "initial integration methods")
        id1 = self.login_connection(fixture["cases"][0]["login"])
        ids = {"$ID1": id1}
        self.assertTrue(isinstance(id1, str) and id1, "first connection ID missing")
        self.assert_connections(fixture["cases"][0]["connections_before"], ids, "expired login connections")
        session_id = self.create_session(profile["root"])
        self.start_event_stream()
        with self.receiver.lock:
            self.receiver.responses = [case["requests"][0]["response"] for case in fixture["cases"]]
        item_ids = ["refresh-item-1", "refresh-item-2", "refresh-item-3"]

        for index, case in enumerate(fixture["cases"]):
            if index == 2:
                id2 = self.login_connection(case["login"])
                self.assertTrue(isinstance(id2, str) and id2 and id2 != id1,
                                "second connection ID missing or reused")
                ids["$ID2"] = id2
            events_before = [event["event"] for event in self.marker_events(profile["root"])]
            self.safe_compare(case["events_before"], events_before, case["name"], "events_before")
            self.assert_connections(case["connections_before"], ids, case["name"] + " connections_before")
            self.run_prompt(session_id, index, item_ids[index], fixture, item_ids)
            events_after = [event["event"] for event in self.marker_events(profile["root"])]
            self.safe_compare(case["events_after"], events_after, case["name"], "events_after")
            self.assert_connections(case["connections_after"], ids, case["name"] + " connections_after")
            with self.receiver.lock:
                self.assertEqual(len(self.receiver.records), index + 1, case["name"] + " model request count")
                record = self.receiver.records[index]
                expected_request = case["requests"][0]
                self.assertEqual(expected_request["model"], "token-model", case["name"] + " fixture model")
                self.assertEqual(expected_request["path"], "/v1/chat/completions",
                                 case["name"] + " fixture request path")
                self.assertTrue(record["path_ok"], case["name"] + " request path")
                self.assertTrue(record["model_ok"], case["name"] + " request model")
                self.assertEqual(record["auth_count"], expected_request["auth_count"],
                                 case["name"] + " Authorization count")
                self.safe_compare(expected_request["matches"],
                                  {"a": record["matches_a"], "b": record["matches_b"],
                                   "c": record["matches_c"]}, case["name"], "request credentials")
                self.assertEqual(record["others_clean"], expected_request["others_clean"],
                                 case["name"] + " other credential locations")
                self.assertTrue(record["completed"].is_set(), case["name"] + " receiver response completion")

        self.stop_event_stream()
        successful = [event for event in self.execution_events
                      if event.get("type") == "session.execution.succeeded"
                      and isinstance(event.get("data"), dict)
                      and event["data"].get("sessionID") == session_id]
        self.assertEqual(len(successful), 3, "successful execution SSE count")
        final_events = [event["event"] for event in self.marker_events(profile["root"])]
        self.assertEqual(final_events.count("refresh"), 1, "refresh callback count")
        self.assertEqual(final_events.count("authorize"), 2, "authorize callback count")
        self.assertEqual(final_events.count("callback"), 2, "OAuth callback count")
        final_records = self.close_product(profile)
        self.assertEqual(len(final_records), 3, "final model request count")
        for record in final_records:
            self.assertTrue(record["others_clean"], "synthetic credential appeared outside expected Authorization")


if __name__ == "__main__":
    unittest.main()
