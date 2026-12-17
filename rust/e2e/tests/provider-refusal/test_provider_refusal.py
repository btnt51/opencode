"""Public provider refresh refusal and retry checks."""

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
    "OPENCODE_TEST_REFUSAL_PLUGIN": "b4708be390b0e05e2bcff012855bcc4cf02364ad7776d313ae74e3d7fdda7d1f",
    "OPENCODE_TEST_TOKEN_CONSUMER": "b55629dcd9aa4518d31ed50680b1f52389a8cd03764b0cfac878e2e610e08686",
    "OPENCODE_TEST_REFUSAL_CASES": "68de983186ece0798d07c72bc7979c768998589670b174bff5e49f2246d46c73",
}
TOKENS = ("synthetic-access-a", "synthetic-refresh-a",
          "synthetic-access-b", "synthetic-refresh-b")
PORT = 49377


class Receiver(http.server.ThreadingHTTPServer):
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
        super().__init__(("127.0.0.1", PORT), ReceiverHandler)

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(1)
        with self.lock:
            self.tcp_count += 1
        return sock, address


class ReceiverHandler(http.server.BaseHTTPRequestHandler):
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
            response_text = self.server.responses[index] if index < len(self.server.responses) else "UNEXPECTED"
            record = {
                "path_ok": self.path == "/v1/chat/completions",
                "model_ok": body.get("model") == "token-model",
                "auth_count": len(auth_values),
                "matches_a": auth == "Bearer synthetic-access-a",
                "matches_b": auth == "Bearer synthetic-access-b",
                "others_clean": not any(token in non_auth for token in TOKENS),
                "completed": threading.Event(),
            }
            self.server.records.append(record)
        chunks = [
            {"id": "m5-provider-refusal", "object": "chat.completion.chunk", "created": 1,
             "model": body.get("model"),
             "choices": [{"index": 0, "delta": {"role": "assistant", "content": response_text},
                          "finish_reason": None}]},
            {"id": "m5-provider-refusal", "object": "chat.completion.chunk", "created": 1,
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


class ProviderRefusalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-provider-refusal-")
        self.area = Path(self.temp.name).resolve()
        self.product = None
        self.receiver = None
        self.receiver_thread = None
        self.threads = []
        self.output_lines = []
        self.output_lock = threading.Lock()
        self.output_queue = queue.Queue()
        self.event_response = None
        self.event_thread = None
        self.event_queue = queue.Queue()
        self.event_closing = False
        self.event_errors = []
        self.event_lock = threading.Lock()
        self.observed_events = []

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
        for thread in self.threads + ([self.event_thread] if self.event_thread else []):
            thread.join(timeout=2)
        if self.receiver is not None:
            self.receiver.shutdown()
            self.receiver.server_close()
        if self.receiver_thread is not None:
            self.receiver_thread.join(timeout=3)
        self.temp.cleanup()

    def input_file(self, env_name):
        value = os.environ.get(env_name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + env_name + " is required")
        path = Path(value)
        self.assertTrue(path.is_file(), env_name + " must be a file")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), HASHES[env_name],
                         env_name + " SHA-256 mismatch")
        return path

    def input_dir(self, env_name):
        value = os.environ.get(env_name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + env_name + " is required")
        self.assertTrue(Path(value).is_dir(), env_name + " must be a directory")
        return value

    def fixture(self):
        value = json.loads(self.input_file("OPENCODE_TEST_REFUSAL_CASES").read_bytes())
        self.assertEqual(len(value["cases"]), 3, "public case count")
        return value

    def new_profile(self):
        root = (self.area / "ROOT").resolve()
        ctl = self.area / "control"
        result = {
            "root": root, "ctl": ctl, "db": ctl / "sessions.sqlite", "home": ctl / "home",
            "tmp": ctl / "tmp", "config": ctl / "xdg-config", "data": ctl / "xdg-data",
            "cache": ctl / "xdg-cache", "state": ctl / "xdg-state",
            "empty": ctl / "EMPTY_DIR", "plugins": ctl / "plugins",
        }
        for name, path in result.items():
            if name != "db":
                path.mkdir(parents=True, exist_ok=True)
        return result

    def plugins(self, profile, redact_error=False):
        self.sources = {
            "OPENCODE_TEST_REFUSAL_PLUGIN": self.input_file("OPENCODE_TEST_REFUSAL_PLUGIN"),
            "OPENCODE_TEST_TOKEN_CONSUMER": self.input_file("OPENCODE_TEST_TOKEN_CONSUMER"),
            "OPENCODE_TEST_REFUSAL_CASES": self.input_file("OPENCODE_TEST_REFUSAL_CASES"),
        }
        node_modules = profile["plugins"] / "node_modules"
        scoped = node_modules / "@opencode"
        scoped.mkdir(parents=True)
        (scoped / "plugin").symlink_to(self.input_dir("OPENCODE_TEST_PLUGIN_ROOT"), target_is_directory=True)
        (node_modules / "effect").symlink_to(self.input_dir("OPENCODE_TEST_EFFECT_ROOT"), target_is_directory=True)
        targets = {
            "OPENCODE_TEST_REFUSAL_PLUGIN": profile["plugins"] / "refusal.ts",
            "OPENCODE_TEST_TOKEN_CONSUMER": profile["plugins"] / "token_consumer.ts",
        }
        self.loaded = {}
        for name, target in targets.items():
            shutil.copyfile(self.sources[name], target)
            expected_hash = HASHES[name]
            if redact_error and name == "OPENCODE_TEST_REFUSAL_PLUGIN":
                original = b'new Error("Fixture refresh denied")'
                replacement = b'new Error("Bearer " + credential.access + " refresh_token=" + credential.refresh)'
                contents = target.read_bytes()
                self.assertEqual(contents.count(original), 1, "refusal message replacement count")
                target.write_bytes(contents.replace(original, replacement, 1))
                expected_hash = "a444272d2b3ebe972424660a2de97158a38873eba6d98d93c4eb293101d74240"
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), expected_hash,
                             name + " loaded copy SHA-256 mismatch")
            self.loaded[name] = target
        self.loaded_hashes = dict(HASHES)
        if redact_error:
            self.loaded_hashes["OPENCODE_TEST_REFUSAL_PLUGIN"] = (
                "a444272d2b3ebe972424660a2de97158a38873eba6d98d93c4eb293101d74240")
        return list(self.loaded.values())

    def start_receiver(self):
        self.receiver = Receiver()
        self.receiver_thread = threading.Thread(target=self.receiver.serve_forever, daemon=True)
        self.receiver_thread.start()

    def read_pipe(self, stream, label):
        for line in stream:
            with self.output_lock:
                self.output_lines.append(line)
            self.output_queue.put((label, line))
        self.output_queue.put((label, None))

    def start_server(self, profile, loaded_plugins):
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        env = {
            "PATH": os.environ.get("PATH", ""), "HOME": str(profile["home"]),
            "XDG_CONFIG_HOME": str(profile["config"]), "XDG_DATA_HOME": str(profile["data"]),
            "XDG_CACHE_HOME": str(profile["cache"]), "XDG_STATE_HOME": str(profile["state"]),
            "TMPDIR": str(profile["tmp"]), "OPENCODE_RUST_HTTP_TOKEN": token,
            "OPENCODE_TEST_PLUGIN_ROOT": self.input_dir("OPENCODE_TEST_PLUGIN_ROOT"),
            "OPENCODE_TEST_EFFECT_ROOT": self.input_dir("OPENCODE_TEST_EFFECT_ROOT"),
        }
        command = [
            os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(profile["db"]),
            "--directory", str(profile["root"]), "--base-url", "http://127.0.0.1:49377/v1",
            "--model", "token-model", "--bun", os.environ["OPENCODE_BUN"],
            "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", "--step-accounting", "logical",
            "--instructions", "v2", "--instruction-config", str(profile["empty"]),
            "--tool-policy", "none", "--timeout-ms", "15000", "--max-steps", "1",
            "--tui-compat", "on", "--plugin-mode", "effect",
        ]
        for plugin in loaded_plugins:
            command.extend(("--plugin", str(plugin)))
        process = subprocess.Popen(command, cwd=profile["root"], env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.product = {"process": process, "token": token}
        for label, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
            thread = threading.Thread(target=self.read_pipe, args=(stream, label), daemon=True)
            thread.start()
            self.threads.append(thread)
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            try:
                label, line = self.output_queue.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("server ready event exceeded 70 seconds") from error
            if label != "stdout":
                continue
            if line is None:
                self.fail("server stdout reached EOF before ready")
            try:
                ready = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ready.get("event") == "ready":
                self.base_url = ready["url"].rstrip("/")
                self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
                return
        self.fail("server ready event exceeded 70 seconds")

    def http(self, method, path, body=None, bearer=False, timeout=10, accept=None):
        headers = {"Authorization": "Bearer " + self.product["token"] if bearer else self.basic}
        if accept:
            headers["Accept"] = accept
        payload = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        if payload is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base_url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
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

    def location_query(self, root):
        return urllib.parse.urlencode({"location[directory]": str(root)})

    def get_integration(self, fixture):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status, _raw, response = self.http("GET", "/api/integration/fixture-login",
                                                timeout=min(10, deadline-time.monotonic()))
            if status == 200:
                value = self.data(response)
                self.compare(fixture["initial"], value, "initial", "integration")
                return value
            self.assertEqual(status, 404, "unexpected integration lookup status")
            time.sleep(min(0.05, max(0, deadline-time.monotonic())))
        self.fail("fixture login integration did not register in ten seconds")

    def connections(self):
        status, _raw, response = self.http("GET", "/api/integration/fixture-login")
        self.assertEqual(status, 200, "integration GET failed")
        return self.data(response).get("connections")

    def login(self, value):
        path = "/api/integration/fixture-login/connect/oauth"
        status, _raw, response = self.http("POST", path,
                                           {"methodID": "fixture-code", "label": value["label"]})
        self.assertEqual(status, 200, "OAuth connection start failed")
        connect = self.data(response)
        self.assertTrue(isinstance(connect, dict), "OAuth connect response shape")
        self.assertEqual(connect.get("mode"), value["mode"], "OAuth connect mode")
        attempt = connect.get("attemptID")
        self.assertTrue(isinstance(attempt, str) and attempt, "OAuth attempt ID missing")
        attempt_path = path + "/" + urllib.parse.quote(attempt, safe="")
        status, raw, _complete = self.http("POST", attempt_path + "/complete", {"code": value["code"]})
        self.assertEqual(status, value["completed"], "OAuth completion status")
        self.assertEqual(raw, b"", "OAuth completion response body")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status, _raw, response = self.http("GET", attempt_path,
                                                timeout=min(10, deadline-time.monotonic()))
            self.assertEqual(status, 200, "OAuth attempt GET failed")
            if self.data(response).get("status") == value["status"]:
                break
            time.sleep(min(0.05, max(0, deadline-time.monotonic())))
        else:
            self.fail("OAuth attempt did not complete")
        connection = next((entry for entry in self.connections()
                           if entry.get("label") == value["label"]), None)
        self.assertTrue(isinstance(connection, dict), "OAuth connection missing")
        self.assertEqual(connection.get("method"), "oauth", "OAuth connection method")
        return connection.get("id")

    def substitute(self, value, replacements):
        if isinstance(value, dict):
            return {key: self.substitute(item, replacements) for key, item in value.items()}
        if isinstance(value, list):
            return [self.substitute(item, replacements) for item in value]
        if isinstance(value, str):
            for marker, replacement in replacements.items():
                value = value.replace(marker, replacement)
        return value

    def marker_events(self, root):
        path = root / "refresh-events.jsonl"
        if not path.exists():
            return []
        raw = path.read_bytes()
        self.assert_no_tokens(raw, "refresh marker")
        return [json.loads(line) for line in raw.splitlines() if line]

    def start_events(self):
        req = urllib.request.Request(self.base_url + "/api/event",
                                     headers={"Authorization": self.basic, "Accept": "text/event-stream"})
        self.event_response = urllib.request.urlopen(req, timeout=10)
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

    def wait_terminal(self, expected, session_id, deadline):
        while time.monotonic() < deadline:
            try:
                event = self.event_queue.get(timeout=min(10, deadline-time.monotonic()))
            except queue.Empty:
                continue
            if event is None:
                self.fail("SSE reached EOF before terminal event")
            if event.get("malformed"):
                self.fail("malformed SSE frame")
            self.observed_events.append(event)
            data = event.get("data") if isinstance(event.get("data"), dict) else {}
            if event.get("type") == expected.get("type") and data.get("sessionID") == session_id:
                expected_data = expected.get("data", {})
                projected_data = {field: data.get(field) for field in expected_data}
                self.compare(expected, {"type": event.get("type"), "data": projected_data},
                             "terminal", "event")
                return
        self.fail("terminal event exceeded 35 seconds")

    def stop_events(self):
        self.event_closing = True
        self.event_response.close()
        self.event_response = None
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

    def api_data(self, method, path):
        status, _raw, response = self.http(method, path)
        self.assertEqual(status, 200, "public API request failed")
        return self.data(response)

    def wait_active_empty(self, root, deadline):
        path = "/api/session/active?" + self.location_query(root)
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            if remaining >= 0.01:
                status, _raw, response = self.http("GET", path, timeout=min(10, remaining))
                self.assertEqual(status, 200, "active-session GET failed")
                value = self.data(response)
                if value == {}:
                    return value
            time.sleep(min(0.03, max(0, deadline - time.monotonic())))
        self.fail("active-session list did not become empty")

    def create_session(self, root):
        body = {"id": "refusal-session", "title": "Refusal test", "location": {"directory": str(root)}}
        status, _raw, response = self.http("POST", "/api/session", body)
        self.assertEqual(status, 200, "Session creation failed")
        self.assertEqual(self.data(response).get("id"), "refusal-session", "Session ID")
        return "refusal-session"

    def check_session(self, root, session_id):
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "?" + self.location_query(root)
        data = self.api_data("GET", path)
        self.assertEqual(data.get("id"), session_id, "Session identity")
        self.assertEqual(data.get("title"), "Refusal test", "Session title")
        self.assertEqual(data.get("location", {}).get("directory"), str(root), "Session location")

    def prompt(self, root, session_id, text):
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt?" + self.location_query(root)
        status, _raw, response = self.http("POST", path, {"text": text})
        self.assertEqual(status, 200, "prompt admission failed")
        item_id = self.data(response).get("id")
        self.assertTrue(isinstance(item_id, str) and item_id, "prompt item ID missing")
        return item_id

    def m2(self, command_id, operation, **fields):
        status, _raw, response = self.http("POST", "/experimental/m2/command",
                                           {"id": command_id, "op": operation, **fields}, bearer=True)
        self.assertEqual(status, 200, "M2 command failed")
        self.assertTrue(isinstance(response, dict), "M2 response shape")
        self.assertEqual(response.get("id"), command_id, "M2 response ID")
        self.assertIs(response.get("ok"), True, "M2 command failed")
        self.assertIn("result", response, "M2 result field")
        return response["result"]

    def project_messages(self, entries):
        self.assertTrue(isinstance(entries, list), "history entries shape")
        result = []
        for entry in entries:
            kind = entry.get("type")
            projected = {"type": kind}
            if kind == "user":
                projected["text"] = entry.get("text")
            elif kind == "idle":
                projected["outcome"] = entry.get("outcome")
                if "error" in entry:
                    projected["error"] = entry["error"]
            elif kind == "assistant":
                for key in ("content", "finish"):
                    if key in entry:
                        projected[key] = entry[key]
            result.append(projected)
        return result

    def case_state(self, case, root, session_id, replacements):
        events = [entry.get("event") for entry in self.marker_events(root)]
        self.compare(case["events_after"], events, case["name"], "events_after")
        self.compare(self.substitute(case["connections_after"], replacements), self.connections(),
                     case["name"], "connections")
        query = self.location_query(root)
        sid = urllib.parse.quote(session_id, safe="")
        self.compare(case["inbox"], self.api_data("GET", "/api/session/" + sid + "/inbox?" + query),
                     case["name"], "inbox")
        history_path = "/api/session/" + sid + "/message?order=asc&limit=100&" + query
        history = self.api_data("GET", history_path)
        self.compare(case["messages"], self.project_messages(history), case["name"], "history")

    def m2_history(self, command_id, session_id):
        return self.m2(command_id, "session.history", sessionID=session_id)

    def counts(self):
        with self.receiver.lock:
            return self.receiver.tcp_count, self.receiver.http_count, self.receiver.unexpected, list(self.receiver.records)

    def check_receiver(self, case, expected_count):
        tcp, http_count, unexpected, records = self.counts()
        self.assertEqual(tcp, expected_count, case["name"] + " TCP connection count")
        self.assertEqual(http_count, expected_count, case["name"] + " HTTP request count")
        self.assertEqual(unexpected, 0, case["name"] + " unexpected HTTP method count")
        self.assertEqual(len(records), expected_count, case["name"] + " response record count")
        self.assertEqual(len(case["requests"]), 0 if expected_count == 0 else 1,
                         case["name"] + " fixture request count")
        if expected_count == 0:
            return
        expected = case["requests"][0]
        record = records[-1]
        self.assertEqual(expected.get("path"), "/v1/chat/completions", case["name"] + " fixture path")
        self.assertTrue(record["path_ok"], case["name"] + " request path")
        self.assertEqual(expected.get("model"), "token-model", case["name"] + " fixture model")
        self.assertTrue(record["model_ok"], case["name"] + " request model")
        self.assertEqual(record["auth_count"], expected["auth_count"], case["name"] + " Authorization count")
        self.compare(expected["matches"], {"a": record["matches_a"], "b": record["matches_b"]},
                     case["name"], "credentials")
        self.assertEqual(record["others_clean"], expected["others_clean"], case["name"] + " other token locations")
        self.assertTrue(record["completed"].is_set(), case["name"] + " receiver response")

    def bridge_paths(self, profile):
        return set(profile["tmp"].glob("opencode-rust-bridge-*"))

    def close_server(self, profile):
        process = self.product["process"]
        self.assertIsNone(process.poll(), "server exited before close")
        before = self.bridge_paths(profile)
        self.assertTrue(before, "bridge profile not observed before close")
        started = time.monotonic()
        status, _raw, response = self.http("POST", "/experimental/m2/command",
                                           {"id": "close", "op": "close"}, bearer=True)
        self.assertEqual(status, 200, "M2 close request failed")
        self.assertEqual(response.get("id"), "close", "M2 close response ID")
        self.assertIs(response.get("ok"), True, "M2 close failed")
        self.assertIn("result", response, "M2 result field")
        self.assertIsNone(response["result"], "M2 close result")
        deadline = started + 10
        try:
            exit_code = process.wait(timeout=max(0, deadline-time.monotonic()))
        except subprocess.TimeoutExpired:
            self.fail("close exceeded ten seconds")
        self.assertEqual(exit_code, 0, "server exit code")
        for thread in self.threads:
            thread.join(timeout=max(0, deadline-time.monotonic()))
            self.assertFalse(thread.is_alive(), "server output did not reach EOF")
        if self.event_response is not None:
            self.stop_events()
        while any(path.exists() or path.is_symlink() for path in before) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(any(path.exists() or path.is_symlink() for path in before),
                         "bridge profile path or symlink remained")
        self.assertFalse(self.bridge_paths(profile), "new bridge profile path remained")
        self.assertLessEqual(time.monotonic()-started, 10, "close and cleanup exceeded ten seconds")
        for line in self.output_lines:
            self.assert_no_tokens(line, "server stdout/stderr")
        for name, source in self.sources.items():
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), HASHES[name],
                             name + " source changed")
        for name, loaded in self.loaded.items():
            self.assertEqual(hashlib.sha256(loaded.read_bytes()).hexdigest(), self.loaded_hashes[name],
                             name + " loaded copy changed")
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None and not stream.closed:
                stream.close()
        return self.counts()

    def test_refused_refresh_then_retry_and_reuse(self):
        fixture = self.fixture()
        profile = self.new_profile()
        loaded_plugins = self.plugins(profile)
        self.start_receiver()
        self.start_server(profile, loaded_plugins)
        session_id = self.create_session(profile["root"])
        self.check_session(profile["root"], session_id)
        self.get_integration(fixture)
        connection_id = self.login(fixture["login"])
        self.assertTrue(isinstance(connection_id, str) and connection_id, "connection ID missing")
        ids = {"$SESSION": session_id, "$ID1": connection_id}
        self.compare(self.substitute(fixture["cases"][0]["connections_before"], ids),
                     self.connections(), "login", "connections")
        self.start_events()
        with self.receiver.lock:
            self.receiver.responses = [case["requests"][0]["response"]
                                       for case in fixture["cases"] if case["requests"]]
        item_ids = []
        for index, case in enumerate(fixture["cases"]):
            self.check_session(profile["root"], session_id)
            before_events = [event.get("event") for event in self.marker_events(profile["root"])]
            self.compare(case["events_before"], before_events, case["name"], "events_before")
            self.compare(self.substitute(case["connections_before"], ids), self.connections(),
                         case["name"], "connections_before")
            item_id = self.prompt(profile["root"], session_id, case["input"])
            self.assertNotIn(item_id, item_ids, "prompt item IDs must be unique")
            item_ids.append(item_id)
            terminal = self.substitute(case["terminal"], ids)
            deadline = time.monotonic() + 35
            self.wait_terminal(terminal, session_id, deadline)
            self.compare(case["active"], self.wait_active_empty(profile["root"], deadline),
                         case["name"], "active")
            self.check_session(profile["root"], session_id)
            self.case_state(case, profile["root"], session_id, ids)
            self.check_receiver(case, 0 if index == 0 else index)
        self.assertEqual(len(item_ids), 3, "accepted prompt IDs")
        self.stop_events()
        terminal_types = [event.get("type") for event in self.observed_events
                          if isinstance(event.get("data"), dict)
                          and event["data"].get("sessionID") == session_id
                          and event.get("type") in ("session.execution.failed", "session.execution.succeeded")]
        self.compare([case["terminal"]["type"] for case in fixture["cases"]], terminal_types,
                     "final", "terminal sequence")
        tcp, http_count, unexpected, records = self.close_server(profile)
        self.assertEqual((tcp, http_count, unexpected), (2, 2, 0), "final TCP/request totals")
        self.assertEqual(len(records), 2, "final request record count")
        self.compare(fixture["cases"][-1]["events_after"],
                     [event.get("event") for event in self.marker_events(profile["root"])],
                     "final", "marker events")
        terminal_types = [event.get("type") for event in self.observed_events
                          if isinstance(event.get("data"), dict)
                          and event["data"].get("sessionID") == session_id
                          and event.get("type") in ("session.execution.failed", "session.execution.succeeded")]
        self.compare([case["terminal"]["type"] for case in fixture["cases"]], terminal_types,
                     "final", "terminal sequence")

    def test_refusal_error_redacts_grant_and_retry_keeps_connection(self):
        fixture = self.fixture()
        profile = self.new_profile()
        loaded_plugins = self.plugins(profile, redact_error=True)
        self.start_receiver()
        self.start_server(profile, loaded_plugins)
        session_id = self.create_session(profile["root"])
        self.check_session(profile["root"], session_id)
        self.get_integration(fixture)
        connection_id = self.login(fixture["login"])
        self.assertTrue(isinstance(connection_id, str) and connection_id, "connection ID missing")
        replacements = {"$SESSION": session_id, "$ID1": connection_id}
        self.start_events()
        with self.receiver.lock:
            self.receiver.responses = [case["requests"][0]["response"]
                                       for case in fixture["cases"] if case["requests"]]

        first = fixture["cases"][0]
        self.compare(first["events_before"],
                     [entry.get("event") for entry in self.marker_events(profile["root"])],
                     first["name"], "events_before")
        self.compare(self.substitute(first["connections_before"], replacements), self.connections(),
                     first["name"], "connections_before")
        first_item = self.prompt(profile["root"], session_id, first["input"])
        expected_error = {"type": "provider.auth", "message": "Authorization failed"}
        failed_terminal = {"type": "session.execution.failed",
                           "data": {"sessionID": session_id, "error": expected_error}}
        deadline = time.monotonic() + 35
        self.wait_terminal(failed_terminal, session_id, deadline)
        self.compare(first["active"], self.wait_active_empty(profile["root"], deadline),
                     "redacted-refusal", "active")
        self.check_session(profile["root"], session_id)

        query = self.location_query(profile["root"])
        sid = urllib.parse.quote(session_id, safe="")
        error_messages = [{"type": "user", "text": first["input"]},
                          {"type": "idle", "outcome": "failed", "error": expected_error}]
        v2_history = self.api_data("GET", "/api/session/" + sid
                                   + "/message?order=asc&limit=100&" + query)
        self.compare(error_messages, self.project_messages(v2_history), "redacted-refusal", "V2 history")
        self.compare(first["inbox"], self.api_data("GET", "/api/session/" + sid + "/inbox?" + query),
                     "redacted-refusal", "inbox")
        self.compare(self.substitute(first["connections_after"], replacements), self.connections(),
                     "redacted-refusal", "connections")
        self.check_receiver(first, 0)

        history = self.m2_history("redacted-history", session_id)
        self.assertTrue(isinstance(history, dict), "M2 history result shape")
        messages = history.get("messages")
        self.assertTrue(isinstance(messages, list), "M2 history messages shape")
        user_messages = [message for message in messages if isinstance(message, dict)
                         and message.get("role") == "user" and message.get("itemID") == first_item]
        self.assertEqual(len(user_messages), 1, "M2 user item count")
        self.assertEqual(user_messages[0].get("content"), first["input"], "M2 user content")
        last = history.get("lastExecution")
        self.assertTrue(isinstance(last, dict), "M2 lastExecution shape")
        self.assertEqual(last.get("itemID"), first_item, "M2 lastExecution item ID")
        self.assertEqual(last.get("status"), "failed", "M2 lastExecution status")

        second = fixture["cases"][1]
        self.compare(second["events_before"],
                     [entry.get("event") for entry in self.marker_events(profile["root"])],
                     second["name"], "events_before")
        self.compare(self.substitute(second["connections_before"], replacements), self.connections(),
                     second["name"], "connections_before")
        second_item = self.prompt(profile["root"], session_id, second["input"])
        self.assertNotEqual(first_item, second_item, "prompt item IDs must differ")
        deadline = time.monotonic() + 35
        self.wait_terminal(self.substitute(second["terminal"], replacements), session_id, deadline)
        self.compare(second["active"], self.wait_active_empty(profile["root"], deadline),
                     second["name"], "active")
        self.check_session(profile["root"], session_id)
        normalized_messages = self.substitute(second["messages"],
                                              {**replacements, "Fixture refresh denied": "Authorization failed"})
        history_path = "/api/session/" + sid + "/message?order=asc&limit=100&" + query
        self.compare(normalized_messages, self.project_messages(self.api_data("GET", history_path)),
                     second["name"], "history")
        self.compare(second["inbox"], self.api_data("GET", "/api/session/" + sid + "/inbox?" + query),
                     second["name"], "inbox")
        self.compare(self.substitute(second["connections_after"], replacements), self.connections(),
                     second["name"], "connections_after")
        self.compare(second["events_after"],
                     [entry.get("event") for entry in self.marker_events(profile["root"])],
                     second["name"], "events_after")
        self.check_receiver(second, 1)
        self.stop_events()
        tcp, requests, unexpected, records = self.close_server(profile)
        self.assertEqual((tcp, requests, unexpected), (1, 1, 0), "final protected receiver counts")
        self.assertEqual(len(records), 1, "final protected receiver record count")
        terminal_types = [event.get("type") for event in self.observed_events
                          if isinstance(event.get("data"), dict)
                          and event["data"].get("sessionID") == session_id
                          and event.get("type") in ("session.execution.failed", "session.execution.succeeded")]
        self.compare(["session.execution.failed", "session.execution.succeeded"], terminal_types,
                     "redacted-refusal", "terminal sequence")


if __name__ == "__main__":
    unittest.main()
