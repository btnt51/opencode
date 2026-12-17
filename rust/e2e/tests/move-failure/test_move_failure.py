"""Public move-failure and queued-input preservation checks."""

import base64
import http.server
import json
import os
import queue
import stat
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


FIRST_TEXT = "MOVE_FIRST"
QUEUED_TEXT = "MOVE_QUEUED"
FIRST_DONE = "FIRST_DONE"
QUEUED_DONE = "QUEUED_DONE"


class ModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        super().__init__(("127.0.0.1", 0), ModelHandler)


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        completed = threading.Event()
        with self.server.lock:
            self.server.requests.append({"body": body, "completed": completed})
            index = len(self.server.requests)
        text = FIRST_DONE if index == 1 else QUEUED_DONE if index == 2 else "UNEXPECTED_MODEL_CALL"
        model = body.get("model", "move-model")
        chunks = [
            {"id": "m5-move-failure", "object": "chat.completion.chunk", "created": 1,
             "model": model,
             "choices": [{"index": 0, "delta": {"role": "assistant", "content": text},
                          "finish_reason": None}]},
            {"id": "m5-move-failure", "object": "chat.completion.chunk", "created": 1,
             "model": model, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ]
        payload = b"".join(b"data: " + json.dumps(chunk).encode() + b"\n\n" for chunk in chunks)
        payload += b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        completed.set()


class MoveFailureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-move-failure-")
        self.area = Path(self.temp.name).resolve()
        self.server = None
        self.reader = None
        self.model = ModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()

    def tearDown(self):
        if self.server is not None and self.server.poll() is None:
            self.server.terminate()
            try:
                self.server.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.server.kill()
                self.server.wait(timeout=3)
        if self.server is not None:
            for stream in (self.server.stdin, self.server.stdout, self.server.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        if self.reader is not None:
            self.reader.join(timeout=2)
        self.model.shutdown()
        self.model.server_close()
        self.model_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def profile(self):
        root = self.area / "profile"
        source = (root / "SOURCE").resolve()
        dest = (root / "DEST").resolve()
        control = root / "control"
        home, tmp = control / "home", control / "tmp"
        xdg_config, xdg_data = control / "xdg-config", control / "xdg-data"
        xdg_cache, xdg_state = control / "xdg-cache", control / "xdg-state"
        instructions = control / "instructions"
        for path in (source, dest, home, tmp, xdg_config, xdg_data, xdg_cache, xdg_state, instructions):
            path.mkdir(parents=True, exist_ok=True)
        target = dest / "target.txt"
        missing = dest / "missing"
        controls = {
            source / "source-control.txt": b"SOURCE_CONTROL\n",
            dest / "target.txt": b"DEST_TARGET_CONTROL\n",
            dest / "dest-control.txt": b"DEST_CONTROL\n",
        }
        for path, body in controls.items():
            path.write_bytes(body)
            path.chmod(0o644)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644)
        return {"root": root, "source": source, "dest": dest, "target": target, "missing": missing,
                "control": control, "home": home, "tmp": tmp, "xdg_config": xdg_config,
                "xdg_data": xdg_data, "xdg_cache": xdg_cache, "xdg_state": xdg_state,
                "instructions": instructions, "controls": controls}

    def file_snapshot(self, profile):
        values = {}
        for directory in (profile["source"], profile["dest"]):
            for path in sorted(directory.rglob("*")):
                relative = path.relative_to(profile["root"]).as_posix()
                if path.is_file():
                    values[relative] = path.read_bytes()
                elif path.is_dir():
                    values[relative + "/"] = None
        return values

    def assert_files_unchanged(self, expected, profile, label):
        self.assertEqual(expected, self.file_snapshot(profile), "SOURCE/DEST files changed " + label)

    def start_server(self, profile):
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        self.token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(profile["home"]),
            "XDG_CONFIG_HOME": str(profile["xdg_config"]),
            "XDG_DATA_HOME": str(profile["xdg_data"]),
            "XDG_CACHE_HOME": str(profile["xdg_cache"]),
            "XDG_STATE_HOME": str(profile["xdg_state"]),
            "TMPDIR": str(profile["tmp"]),
            "OPENCODE_RUST_HTTP_TOKEN": self.token,
        }
        command = [
            str(binary), "serve", "--port", "0", "--db", str(profile["control"] / "sessions.sqlite"),
            "--directory", str(profile["source"]), "--base-url",
            "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
            "--model", "move-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "none",
            "--max-steps", "2", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(profile["instructions"]),
        ]
        self.server = subprocess.Popen(command, cwd=profile["source"], env=self.env,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.stdout = queue.Queue()
        self.reader = threading.Thread(target=self.read_output, daemon=True)
        self.reader.start()
        deadline = time.monotonic() + 70
        ready = None
        while time.monotonic() < deadline:
            try:
                event = self.stdout.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("server ready event exceeded 70 seconds") from error
            if event is None:
                self.fail("server exited before ready")
            if event.get("event") == "ready":
                ready = event
                break
        self.assertTrue(isinstance(ready, dict) and isinstance(ready.get("url"), str),
                        "server ready URL was missing")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertEqual(parsed.scheme, "http")
        self.assertEqual(parsed.hostname, "127.0.0.1", "server URL was not loopback")
        self.base_url = ready["url"].rstrip("/")
        self.basic = "Basic " + base64.b64encode(("opencode:" + self.token).encode("ascii")).decode("ascii")

    def read_output(self):
        try:
            for line in self.server.stdout:
                try:
                    self.stdout.put(json.loads(line))
                except json.JSONDecodeError:
                    self.stdout.put({"event": "non-json-output"})
        finally:
            self.stdout.put(None)

    def request(self, method, path, body=None, timeout=10):
        headers = {"Authorization": self.basic}
        payload = None if body is None else json.dumps(body, ensure_ascii=False,
                                                       separators=(",", ":")).encode("utf-8")
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base_url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                parsed = json.loads(raw) if raw else None
                return response.status, raw, parsed
        except urllib.error.HTTPError as error:
            raw = error.read()
            parsed = json.loads(raw) if raw else None
            return error.code, raw, parsed

    def location_query(self, source):
        return urllib.parse.urlencode({"location[directory]": str(source)})

    def response_data(self, response):
        return response.get("data", response) if isinstance(response, dict) else response

    def session_path(self, session_id, suffix=""):
        return "/api/session/" + urllib.parse.quote(session_id, safe="") + suffix

    def create_session(self, profile, title, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "Session creation exceeded first-operation watchdog")
        body = {"title": title, "location": {"directory": str(profile["source"])}}
        status, _raw, response = self.request(
            "POST", "/api/session?" + self.location_query(profile["source"]), body=body,
            timeout=min(10, remaining),
        )
        self.assertEqual(status, 200, "public Session creation failed")
        values = self.response_data(response)
        session_id = values.get("id") if isinstance(values, dict) else None
        self.assertTrue(isinstance(session_id, str) and session_id, "Session id was missing")
        return session_id

    def model_count(self):
        with self.model.lock:
            return len(self.model.requests)

    def wait_model_request(self, previous, deadline):
        while time.monotonic() < deadline:
            with self.model.lock:
                count = len(self.model.requests)
                record = self.model.requests[-1] if count > previous else None
            if record is not None:
                self.assertEqual(count, previous + 1, "one operation produced multiple model requests")
                self.assertTrue(record["completed"].wait(max(0, deadline - time.monotonic())),
                                "model response did not complete before watchdog")
                return record["body"]
            time.sleep(0.02)
        self.fail("synthetic model request did not arrive before watchdog")

    def wait_idle(self, profile, deadline):
        path = "/api/session/active?" + self.location_query(profile["source"])
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.request("GET", path, timeout=min(10, remaining))
            self.assertEqual(status, 200, "public active-session read failed")
            if self.response_data(response) == {}:
                return
            time.sleep(min(0.03, max(0, deadline - time.monotonic())))
        self.fail("Session did not become idle before watchdog")

    def get_json(self, path, timeout=10):
        status, _raw, response = self.request("GET", path, timeout=timeout)
        self.assertEqual(status, 200, "public GET request failed")
        return response

    def public_snapshot(self, profile, session_id, deadline):
        location = self.location_query(profile["source"])
        def read(path):
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "public failure snapshot exceeded queued-scenario watchdog")
            return self.get_json(path, timeout=min(10, remaining))

        return {
            "session": read(self.session_path(session_id) + "?" + location),
            "messages": read(self.session_path(session_id, "/message?order=asc&limit=100&" + location)),
            "inbox": read(self.session_path(session_id, "/inbox?" + location)),
            "active": read("/api/session/active?" + location),
        }

    def exact_json_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(
                self.exact_json_equal(expected[key], actual[key]) for key in expected
            )
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(
                self.exact_json_equal(left, right) for left, right in zip(expected, actual)
            )
        return expected == actual

    def assert_model_user_texts(self, request, expected):
        messages = request.get("messages")
        self.assertTrue(isinstance(messages, list), "model request messages was not an array")
        actual = [message.get("content") for message in messages
                  if isinstance(message, dict) and message.get("role") == "user"]
        self.assertEqual(actual, expected, "model received incorrect user-content sequence")

    def assert_model_conversation(self, request, expected):
        messages = request.get("messages")
        self.assertTrue(isinstance(messages, list), "model request messages was not an array")
        actual = [(message.get("role"), message.get("content")) for message in messages
                  if isinstance(message, dict) and message.get("role") in ("user", "assistant")]
        self.assertEqual(actual, expected, "model conversation order or exact content mismatch")

    def assert_session_identity(self, profile, session_id, title, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "Session identity read exceeded queued-scenario watchdog")
        value = self.response_data(self.get_json(
            self.session_path(session_id) + "?" + self.location_query(profile["source"]),
            timeout=min(10, remaining),
        ))
        self.assertTrue(isinstance(value, dict), "Session response was not an object")
        self.assertEqual(value.get("id"), session_id)
        self.assertEqual(value.get("title"), title)
        location = value.get("location")
        directory = location.get("directory") if isinstance(location, dict) else value.get("directory")
        self.assertEqual(directory, str(profile["source"]), "Session location changed from SOURCE")

    def capture_bridge_profiles(self, profile):
        paths = [path for path in profile["tmp"].iterdir()
                 if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(paths, "no bridge profile existed before Native close")
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in paths),
                        "bridge profile was not an ordinary directory")
        return paths

    def close_server(self, profile):
        profiles = self.capture_bridge_profiles(profile)
        started = time.monotonic()
        deadline = started + 10
        request = urllib.request.Request(
            self.base_url + "/experimental/m2/command",
            data=json.dumps({"id": "close", "op": "close"}).encode("utf-8"),
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=max(0.1, deadline - time.monotonic())) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"id": "close", "ok": True, "result": None})
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "Native close deadline expired before process exit")
        self.assertEqual(self.server.wait(timeout=remaining), 0, "server exit code mismatch")
        self.reader.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.reader.is_alive(), "server output reader did not reach EOF")
        while time.monotonic() < deadline:
            current = [path for path in profile["tmp"].iterdir()
                       if path.name.startswith("opencode-rust-bridge-")]
            if not current and all(not path.exists() for path in profiles):
                self.assertLessEqual(time.monotonic() - started, 10)
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profile remained after Native close")

    def test_move_failures_preserve_queued_input(self):
        profile = self.profile()
        files_before = self.file_snapshot(profile)
        self.assertTrue(profile["target"].is_file() and not profile["target"].is_symlink())
        self.assertFalse(profile["missing"].exists())
        self.assertEqual(list(profile["instructions"].iterdir()), [], "instruction-config was not empty")
        self.start_server(profile)

        title = "Move failure fixture"
        first_deadline = time.monotonic() + 35
        session_id = self.create_session(profile, title, first_deadline)
        prompt = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt?" \
            + self.location_query(profile["source"])
        first_count = self.model_count()
        remaining = first_deadline - time.monotonic()
        status, _raw, _response = self.request("POST", prompt, {"text": FIRST_TEXT}, timeout=min(10, remaining))
        self.assertEqual(status, 200, "first prompt was not admitted")
        first_request = self.wait_model_request(first_count, first_deadline)
        self.assert_model_user_texts(first_request, [FIRST_TEXT])
        self.wait_idle(profile, first_deadline)

        queued_deadline = time.monotonic() + 35
        remaining = queued_deadline - time.monotonic()
        queued_body = {"text": QUEUED_TEXT, "delivery": "queue", "resume": False}
        status, _raw, _response = self.request("POST", prompt, queued_body, timeout=min(10, remaining))
        self.assertEqual(status, 200, "queued prompt was not admitted")
        inbox_path = self.session_path(session_id, "/inbox?" + self.location_query(profile["source"]))
        remaining = queued_deadline - time.monotonic()
        self.assertGreater(remaining, 0, "queued inbox read exceeded queued-scenario watchdog")
        inbox_response = self.get_json(inbox_path, timeout=min(10, remaining))
        inbox = self.response_data(inbox_response)
        self.assertTrue(isinstance(inbox, list), "Session inbox was not a list")
        self.assertEqual(len(inbox), 1, "queued prompt did not create exactly one inbox item")
        queued_item = inbox[0]
        self.assertTrue(isinstance(queued_item, dict), "queued inbox item was not an object")
        queued_id = queued_item.get("id")
        self.assertTrue(isinstance(queued_id, str) and queued_id, "queued inbox ID was missing")
        self.assertEqual(queued_item.get("sessionID"), session_id)
        item_time = queued_item.get("time")
        self.assertTrue(isinstance(item_time, dict), "queued inbox time was not an object")
        self.assertTrue(type(item_time.get("created")) is int, "queued inbox creation time was not an integer")
        self.assertEqual(queued_item.get("type"), "user")
        payload = queued_item.get("payload")
        self.assertTrue(isinstance(payload, dict), "queued inbox payload was not an object")
        self.assertEqual(payload.get("text"), QUEUED_TEXT)
        self.assertEqual(queued_item.get("delivery"), "queue")
        self.assertEqual(self.model_count(), 1, "queued prompt started a premature model request")

        baseline_public = self.public_snapshot(profile, session_id, queued_deadline)
        baseline_files = self.file_snapshot(profile)
        missing_error = {
            "_tag": "InvalidRequestError",
            "message": "Directory does not exist: " + str(profile["missing"]),
        }
        target_error = {
            "_tag": "InvalidRequestError",
            "message": "Not a directory: " + str(profile["target"]),
        }
        for path, expected, label in ((profile["missing"], missing_error, "missing destination"),
                                      (profile["target"], target_error, "file destination")):
            before_public = self.public_snapshot(profile, session_id, queued_deadline)
            before_files = self.file_snapshot(profile)
            self.assertTrue(self.exact_json_equal(baseline_public, before_public),
                            "public Session state changed before " + label)
            self.assertEqual(before_files, baseline_files, "files changed before " + label)
            move_path = self.session_path(session_id, "/move?" + self.location_query(profile["source"]))
            remaining = queued_deadline - time.monotonic()
            self.assertGreater(remaining, 0, "move failure sequence exceeded queued-scenario watchdog")
            status, _raw, body = self.request("POST", move_path, {"directory": str(path)},
                                              timeout=min(10, remaining))
            self.assertEqual(status, 400, label + " did not return HTTP 400")
            self.assertTrue(self.exact_json_equal(expected, body), label + " error JSON mismatch")
            after_public = self.public_snapshot(profile, session_id, queued_deadline)
            after_files = self.file_snapshot(profile)
            self.assertTrue(self.exact_json_equal(before_public, after_public),
                            "public Session state changed after " + label)
            self.assertEqual(before_files, after_files, "SOURCE/DEST files changed after " + label)
            self.assertEqual(self.model_count(), 1, "failed move triggered an extra model request")
            self.assertFalse(profile["missing"].exists(), "missing destination was created by failed move")
            self.assertEqual(profile["target"].read_bytes(), b"DEST_TARGET_CONTROL\n")

        patch_path = self.session_path(session_id, "/inbox/" + urllib.parse.quote(queued_id, safe="")
                                       + "?" + self.location_query(profile["source"]))
        remaining = queued_deadline - time.monotonic()
        self.assertGreater(remaining, 0, "queued scenario exceeded its watchdog before steering")
        status, raw, _response = self.request("PATCH", patch_path, {"delivery": "steer"},
                                              timeout=min(10, remaining))
        self.assertEqual(status, 204, "queued inbox item was not promoted")
        self.assertEqual(raw, b"", "204 inbox promotion returned a body")
        second_request = self.wait_model_request(1, queued_deadline)
        self.assert_model_conversation(second_request, [
            ("user", FIRST_TEXT), ("assistant", FIRST_DONE), ("user", QUEUED_TEXT),
        ])
        self.wait_idle(profile, queued_deadline)

        history_path = self.session_path(session_id, "/message?order=asc&limit=100&"
                                         + self.location_query(profile["source"]))
        remaining = queued_deadline - time.monotonic()
        self.assertGreater(remaining, 0, "history read exceeded queued-scenario watchdog")
        status, _raw, history_response = self.request("GET", history_path, timeout=min(10, remaining))
        self.assertEqual(status, 200, "final Session history was not available")
        history = self.response_data(history_response)
        self.assertTrue(isinstance(history, list), "final history was not a list")
        ordered_messages = []
        for message in history:
            if not isinstance(message, dict):
                continue
            if message.get("type") == "user":
                ordered_messages.append(("user", message.get("text")))
                continue
            if message.get("type") == "assistant" and message.get("finish") == "stop":
                texts = [block.get("text") for block in message.get("content", [])
                         if isinstance(block, dict) and block.get("type") == "text"]
                ordered_messages.extend(("assistant", text) for text in texts)
        self.assertEqual(ordered_messages, [
            ("user", FIRST_TEXT), ("assistant", FIRST_DONE),
            ("user", QUEUED_TEXT), ("assistant", QUEUED_DONE),
        ], "history did not preserve the required sequence")
        remaining = queued_deadline - time.monotonic()
        self.assertGreater(remaining, 0, "final inbox read exceeded queued-scenario watchdog")
        inbox_after = self.response_data(self.get_json(inbox_path, timeout=min(10, remaining)))
        self.assertEqual(inbox_after, [], "inbox was not empty after queued item execution")
        remaining = queued_deadline - time.monotonic()
        self.assertGreater(remaining, 0, "final active read exceeded queued-scenario watchdog")
        active = self.response_data(self.get_json("/api/session/active?" + self.location_query(profile["source"]),
                                                  timeout=min(10, remaining)))
        self.assertEqual(active, {}, "Session remained active after queued execution")
        self.assert_session_identity(profile, session_id, title, queued_deadline)
        self.assertEqual(self.model_count(), 2, "queued input was not executed exactly once")
        self.assertEqual(self.file_snapshot(profile), files_before, "SOURCE/DEST files changed during move failure flow")

        self.assertIsNone(self.server.poll(), "server exited before successful close")
        self.close_server(profile)
        self.assertEqual(self.file_snapshot(profile), files_before, "SOURCE/DEST files changed after close")


if __name__ == "__main__":
    unittest.main()
