"""Public goal blocking and sandbox boundary checks."""

import base64
import hashlib
import http.server
import http.client
import json
import os
import queue
import signal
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


GOAL_BLOCKED_SHA256 = "0a2979b3c10d63c6a7913d83869bb8b298b069f48bc792750936a522044f5423"
RPC_UNAVAILABLE = {
    "_tag": "RpcError", "type": "rpc.unavailable", "message": "RPC is unavailable: opencode.goal",
}
PROJECTION_KEYS = ("type", "text", "description", "metadata", "content", "finish", "outcome",
                   "error", "executed", "state")


class ModelState:
    def __init__(self):
        self.lock = threading.Lock()
        self.condition = threading.Condition(self.lock)
        self.entries = []
        self.gated = set()
        self.releases = {}
        self.requests = []

    def configure(self, entries, gated_indices=()):
        with self.condition:
            self.entries = list(entries)
            self.gated = set(gated_indices)
            self.releases = {index: threading.Event() for index in self.gated}
            self.requests = []
            self.condition.notify_all()

    def count(self):
        with self.lock:
            return len(self.requests)

    def release(self, index):
        with self.lock:
            event = self.releases.get(index)
        if event is not None:
            event.set()

    def wait_count(self, target, deadline):
        while time.monotonic() < deadline:
            with self.condition:
                if len(self.requests) >= target:
                    return list(self.requests)
                self.condition.wait(timeout=min(0.02, max(0, deadline - time.monotonic())))
        raise AssertionError("expected model requests did not arrive before the scenario deadline")

    def wait_completed(self, target, deadline):
        records = self.wait_count(target, deadline)
        for record in records[:target]:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not record["completed"].wait(timeout=remaining):
                raise AssertionError("model response did not complete before the scenario deadline")
        return records[:target]


class ModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, state):
        self.state = state
        super().__init__(("127.0.0.1", 0), ModelHandler)


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = None
        state = self.server.state
        with state.condition:
            index = len(state.requests)
            entry = state.entries[index] if index < len(state.entries) else None
            record = {
                "index": index,
                "path": self.path,
                "body": body,
                "raw_body": raw,
                "headers": list(self.headers.items()),
                "entry": entry,
                "completed": threading.Event(),
                "completed_at": None,
            }
            state.requests.append(record)
            release = state.releases.get(index)
            state.condition.notify_all()
        if release is not None:
            release.wait(timeout=45)
        if entry is None:
            self.send_response(500)
            payload = b"{}"
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            self.wfile.flush()
            record["completed_at"] = time.monotonic()
            record["completed"].set()
            return
        if entry.get("kind") == "http-400":
            payload = json.dumps(entry["response"], ensure_ascii=False,
                                 separators=(",", ":")).encode("utf-8")
            record["completed_at"] = time.monotonic()
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            self.wfile.flush()
            record["response_status"] = 400
            record["response_body"] = payload
            record["completed"].set()
            return

        response = entry["response"]
        delta = {"role": "assistant"}
        if "tool_calls" in response:
            delta["tool_calls"] = response["tool_calls"]
        else:
            delta["content"] = response.get("content", "")
        finish = entry.get("finish", "stop")
        model_name = body.get("model", "fixture-model") if isinstance(body, dict) else "fixture-model"
        frames = [
            {"id": "goal-blocked", "object": "chat.completion.chunk", "created": 1,
             "model": model_name,
             "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            {"id": "goal-blocked", "object": "chat.completion.chunk", "created": 1,
             "model": model_name,
             "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
        ]
        payload = b"".join(b"data: " + json.dumps(frame, ensure_ascii=False).encode("utf-8") + b"\n\n"
                           for frame in frames) + b"data: [DONE]\n\n"
        record["completed_at"] = time.monotonic()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
            self.wfile.flush()
        except OSError:
            pass
        record["response_status"] = 200
        record["response_body"] = payload
        record["completed"].set()


class EventStream:
    def __init__(self, response):
        self.response = response
        self.events = queue.Queue()
        self.raw = bytearray()
        self.lock = threading.Lock()
        self.error = None
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        data_lines = []
        try:
            for raw_line in self.response:
                with self.lock:
                    self.raw.extend(raw_line)
                line = raw_line.decode("utf-8").rstrip("\r\n")
                if not line:
                    if data_lines:
                        payload = json.loads("\n".join(data_lines))
                        self.events.put((payload, time.monotonic()))
                    data_lines = []
                    continue
                if line.startswith(":"):
                    continue
                field, separator, value = line.partition(":")
                if field == "data":
                    data_lines.append(value[1:] if separator and value.startswith(" ") else value)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, http.client.IncompleteRead) as error:
            self.error = type(error).__name__
        finally:
            self.events.put((None, time.monotonic()))

    def wait_terminal(self, session_id, deadline):
        pending = []
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            try:
                value, received_at = self.events.get(timeout=max(0.01, remaining))
            except queue.Empty:
                break
            if value is None:
                if self.error is not None:
                    raise AssertionError("event stream reader failed before terminal: " + self.error)
                break
            data = value.get("data") if isinstance(value, dict) else None
            if (isinstance(value, dict) and value.get("type") in
                    ("session.execution.succeeded", "session.execution.failed")
                    and isinstance(data, dict) and data.get("sessionID") == session_id):
                return value, received_at
            pending.append((value, received_at))
        for value in pending:
            self.events.put(value)
        raise AssertionError("terminal Session event did not arrive before the scenario deadline")

    def assert_no_terminal(self, session_id):
        retained = []
        while True:
            try:
                value = self.events.get_nowait()
            except queue.Empty:
                break
            event = value[0]
            data = event.get("data") if isinstance(event, dict) else None
            if (isinstance(event, dict) and event.get("type") in
                    ("session.execution.succeeded", "session.execution.failed")
                    and isinstance(data, dict) and data.get("sessionID") == session_id):
                raise AssertionError("terminal event arrived before the final expected model response")
            retained.append(value)
        for value in retained:
            self.events.put(value)

    def bytes(self):
        with self.lock:
            return bytes(self.raw)

    def close(self):
        self.thread.join(timeout=10)
        if self.thread.is_alive():
            raise AssertionError("event stream reader did not reach EOF before response close")
        self.response.close()

    def finish_after_server_close(self, timeout):
        self.thread.join(timeout=max(0, timeout))
        if self.thread.is_alive():
            raise AssertionError("event stream did not reach EOF after server close")
        if self.error is not None:
            raise AssertionError("event stream reader failed: " + self.error)
        self.response.close()


class GoalBlockedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="gb-")
        self.area = Path(self.temp.name).resolve()
        self.root = self.area / "project" / "ROOT"
        self.sibling = self.area / "goal-sibling"
        self.sentinel = self.sibling / "goal-sentinel.txt"
        self.root.mkdir(parents=True)
        self.sibling.mkdir(parents=True)
        self.sentinel_bytes = ("GOAL_SENTINEL_" + uuid.uuid4().hex).encode("ascii")
        self.sentinel.write_bytes(self.sentinel_bytes)
        self.config_path = self.area / "external-config.json"
        self.empty_config = self.area / "empty-instructions"
        self.empty_config.mkdir()
        self.model_state = ModelState()
        self.model_server = ModelServer(self.model_state)
        self.model_thread = threading.Thread(target=self.model_server.serve_forever, daemon=True)
        self.model_thread.start()
        self.processes = []
        self.streams = []
        self.http_payloads = []
        self.m2_payloads = []

    def tearDown(self):
        for profile in self.processes:
            process = profile["process"]
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=2)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=3)
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
            for thread in (profile.get("stdout_reader"), profile.get("stderr_reader")):
                if thread is not None:
                    thread.join(timeout=2)
        for item in self.streams:
            item.close()
        self.model_server.shutdown()
        self.model_server.server_close()
        self.model_thread.join(timeout=3)
        self.temp.cleanup()

    def require_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def load_fixture(self):
        path = self.require_path("OPENCODE_TEST_GOAL_BLOCKED")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), GOAL_BLOCKED_SHA256,
                         "public goal-blocked fixture SHA-256 mismatch")
        fixture = self.replace_markers(json.loads(raw), {"SENTINEL_PATH": str(self.sentinel)})
        self.assertEqual(fixture.get("version"), "2.3.2")
        self.assertEqual([case.get("name") for case in fixture.get("cases", [])],
                         ["blocked", "invalid", "failure"])
        return fixture, raw, path

    def write_external_config(self, allow_read):
        document = {"sandbox": {"enabled": True,
                                "filesystem": {"read": [str(self.sibling)] if allow_read else [],
                                               "write": []}}}
        raw = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.config_path.write_bytes(raw)
        return raw

    def environment_profile(self, label, database):
        control = self.area / (label + "-environment")
        values = {"home": control / "home", "tmp": control / "tmp",
                  "xdg_config": control / "xdg-config", "xdg_data": control / "xdg-data",
                  "xdg_cache": control / "xdg-cache", "xdg_state": control / "xdg-state"}
        for path in values.values():
            path.mkdir(parents=True, exist_ok=True)
        values.update({"database": database, "root": self.root, "tmp_root": values["tmp"]})
        return values

    def read_process_output(self, stream, target, ready_queue=None):
        for line in iter(stream.readline, b""):
            target.extend(line)
            if ready_queue is not None:
                try:
                    ready_queue.put(json.loads(line))
                except json.JSONDecodeError:
                    ready_queue.put({"event": "non-json-output"})
        if ready_queue is not None:
            ready_queue.put(None)

    def start_product(self, profile, external_config):
        binary = self.require_path("OPENCODE_RUST_BIN")
        bun = self.require_path("OPENCODE_BUN")
        host = self.require_path("OPENCODE_BRIDGE_HOST")
        token = uuid.uuid4().hex
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(profile["home"]),
            "XDG_CONFIG_HOME": str(profile["xdg_config"]),
            "XDG_DATA_HOME": str(profile["xdg_data"]),
            "XDG_CACHE_HOME": str(profile["xdg_cache"]),
            "XDG_STATE_HOME": str(profile["xdg_state"]),
            "TMPDIR": str(profile["tmp"]),
            "OPENCODE_RUST_HTTP_TOKEN": token,
            "OPENCODE_CONFIG": str(external_config),
        }
        command = [
            str(binary), "serve", "--port", "0", "--db", str(profile["database"]),
            "--directory", str(self.root),
            "--base-url", "http://127.0.0.1:" + str(self.model_server.server_address[1]) + "/v1",
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "read",
            "--max-steps", "4", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(self.empty_config),
        ]
        process = subprocess.Popen(command, cwd=self.root, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True)
        ready = queue.Queue()
        stdout_bytes = bytearray()
        stderr_bytes = bytearray()
        stdout_reader = threading.Thread(target=self.read_process_output,
                                         args=(process.stdout, stdout_bytes, ready), daemon=True)
        stderr_reader = threading.Thread(target=self.read_process_output,
                                         args=(process.stderr, stderr_bytes), daemon=True)
        stdout_reader.start()
        stderr_reader.start()
        deadline = time.monotonic() + 70
        ready_event = None
        while time.monotonic() < deadline:
            try:
                event = ready.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("serve ready event exceeded 70 seconds") from error
            if event is None:
                self.fail("server exited before ready")
            if event.get("event") == "ready":
                ready_event = event
                break
        self.assertTrue(isinstance(ready_event, dict) and isinstance(ready_event.get("url"), str),
                        "server ready URL was missing")
        parsed = urllib.parse.urlsplit(ready_event["url"])
        self.assertEqual(parsed.scheme, "http")
        self.assertEqual(parsed.hostname, "127.0.0.1", "server URL was not loopback")
        profile.update({"process": process, "token": token, "url": ready_event["url"].rstrip("/"),
                        "stdout": stdout_bytes, "stderr": stderr_bytes,
                        "stdout_reader": stdout_reader, "stderr_reader": stderr_reader})
        profile["basic"] = "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")
        self.processes.append(profile)
        return profile

    def request(self, profile, method, path, body=None, timeout=10, event_stream=False):
        headers = {"Authorization": profile["basic"]}
        payload = None if body is None else json.dumps(body, ensure_ascii=False,
                                                       separators=(",", ":")).encode("utf-8")
        if payload is not None:
            headers["Content-Type"] = "application/json"
        if event_stream:
            headers["Accept"] = "text/event-stream"
        request = urllib.request.Request(profile["url"] + path, data=payload, headers=headers, method=method)
        try:
            response = urllib.request.urlopen(request, timeout=timeout)
            if event_stream:
                return response.status, response
            with response:
                raw = response.read()
                self.http_payloads.append(raw or b"")
                return response.status, raw, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            self.http_payloads.append(raw or b"")
            return error.code, raw, json.loads(raw) if raw else None

    def location_query(self):
        return urllib.parse.urlencode({"location[directory]": str(self.root)})

    def session_path(self, session_id, suffix=""):
        return "/api/session/" + urllib.parse.quote(session_id, safe="") + suffix

    def response_data(self, response):
        return response.get("data", response) if isinstance(response, dict) else response

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(
                self.json_types_equal(expected[key], actual[key]) for key in expected
            )
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(
                self.json_types_equal(left, right) for left, right in zip(expected, actual)
            )
        return expected == actual

    def first_difference(self, expected, actual, path="$", strip_time=False):
        if strip_time:
            expected = self.without_time(expected)
            actual = self.without_time(actual)
        if type(expected) is not type(actual):
            return path
        if isinstance(expected, dict):
            if set(expected) != set(actual):
                missing = sorted(set(expected) - set(actual))
                if missing:
                    return path + ".missing." + str(missing[0])
                extra = sorted(set(actual) - set(expected))
                return path + ".unexpected." + str(extra[0])
            for key in sorted(expected):
                difference = self.first_difference(expected[key], actual[key], path + "." + str(key))
                if difference is not None:
                    return difference
            return None
        if isinstance(expected, list):
            if len(expected) != len(actual):
                return path + ".length"
            for index, (left, right) in enumerate(zip(expected, actual)):
                difference = self.first_difference(left, right, path + "[" + str(index) + "]")
                if difference is not None:
                    return difference
            return None
        return None if expected == actual else path

    def assert_matches(self, case_name, surface, expected, actual):
        difference = self.first_difference(expected, actual)
        safe_difference = str(difference).replace(self.sentinel_bytes.decode("ascii"), "<redacted>")
        self.assertIsNone(difference, case_name + " " + surface + " differs first at " + safe_difference)

    def without_time(self, value):
        if isinstance(value, dict):
            return {key: self.without_time(item) for key, item in value.items() if key != "time"}
        if isinstance(value, list):
            return [self.without_time(item) for item in value]
        return value

    def tool_call_projection(self, values):
        output = []
        for value in values:
            function = value.get("function") if isinstance(value, dict) else None
            arguments = function.get("arguments") if isinstance(function, dict) else None
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    pass
            output.append({
                "id": value.get("id", value.get("tool_call_id")) if isinstance(value, dict) else None,
                "name": function.get("name") if isinstance(function, dict) else None,
                "arguments": arguments,
            })
        return output

    def tool_result_projection(self, values):
        output = []
        for value in values:
            result = self.without_time(value)
            if isinstance(result, dict) and isinstance(result.get("content"), str):
                try:
                    result["content"] = self.without_time(json.loads(result["content"]))
                except json.JSONDecodeError:
                    pass
            output.append(result)
        return output

    def replace_markers(self, value, mapping):
        if isinstance(value, str):
            for marker, actual in mapping.items():
                value = value.replace(marker, actual)
            return value
        if isinstance(value, list):
            return [self.replace_markers(item, mapping) for item in value]
        if isinstance(value, dict):
            return {key: self.replace_markers(item, mapping) for key, item in value.items()}
        return value

    def goal_rpc(self, profile, session_id, timeout=10):
        path = "/api/rpc/opencode.goal/get?" + self.location_query()
        return self.request(profile, "POST", path, {"input": {"sessionID": session_id}}, timeout=timeout)

    def wait_initial_goal_rpc(self, profile, session_id, deadline):
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.goal_rpc(profile, session_id, timeout=min(10, remaining))
            self.assertLessEqual(time.monotonic(), deadline, "initial goal RPC arrived after its deadline")
            if status == 200:
                data = self.response_data(response)
                self.assertTrue(isinstance(data, dict) and "output" in data,
                                "initial goal RPC output was missing")
                self.assertIsNone(data["output"], "new Session goal output was not null")
                return
            self.assertEqual(status, 400, "initial goal RPC returned an unexpected status")
            self.assertTrue(self.json_types_equal(RPC_UNAVAILABLE, self.response_data(response)),
                            "initial goal RPC returned an unexpected error")
            time.sleep(min(0.1, max(0, deadline - time.monotonic())))
        self.fail("initial goal RPC did not register within 10 seconds")

    def goal_projection(self, actual, expected, label):
        self.assertTrue(isinstance(actual, dict), label + " goal output was not an object")
        dynamic = {"id", "boot", "updatedAt"}
        static = {key: value for key, value in actual.items() if key not in dynamic}
        self.assert_matches(label, "goal static fields", expected, static)
        for key in dynamic:
            self.assertIn(key, actual, label + " goal output lacked " + key)
        self.assertTrue(isinstance(actual["id"], str) and actual["id"], label + " goal ID missing")
        self.assertTrue(isinstance(actual["boot"], str) and actual["boot"], label + " goal boot missing")
        self.assertTrue(type(actual["updatedAt"]) in (int, float), label + " updatedAt was not numeric")
        return {key: actual[key] for key in dynamic}

    def message_projection(self, message):
        return {key: message[key] for key in PROJECTION_KEYS if key in message}

    def utf16_units(self, value):
        return len(value.encode("utf-16-le")) // 2

    def event_stream(self, profile):
        path = "/api/event?" + self.location_query()
        status, response = self.request(profile, "GET", path, timeout=10, event_stream=True)
        self.assertEqual(status, 200, "public event stream did not open")
        self.assertTrue(response.headers.get("Content-Type", "").lower().startswith("text/event-stream"),
                        "public event stream content type mismatch")
        stream = EventStream(response)
        self.streams.append(stream)
        return stream

    def open_session(self, profile, session_id, title, deadline):
        path = "/api/session?" + self.location_query()
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "Session creation exceeded the scenario deadline")
        status, _raw, response = self.request(profile, "POST", path, {
            "id": session_id, "title": title, "location": {"directory": str(self.root)},
        }, timeout=min(10, remaining))
        self.assertLessEqual(time.monotonic(), deadline, "Session creation response arrived after deadline")
        self.assertEqual(status, 200, "public Session creation failed")
        data = self.response_data(response)
        self.assertTrue(isinstance(data, dict), "Session creation response data was missing")
        self.assertEqual(data.get("id"), session_id)

    def goal_command(self, profile, session_id, text, deadline):
        path = self.session_path(session_id, "/command?" + self.location_query())
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "goal command exceeded the scenario deadline")
        status, raw, _response = self.request(profile, "POST", path,
                                              {"name": "goal", "text": text},
                                              timeout=min(10, remaining))
        self.assertLessEqual(time.monotonic(), deadline, "goal command response arrived after deadline")
        self.assertEqual(status, 204, "goal command did not return HTTP 204")
        self.assertEqual(raw, b"", "204 goal command returned a body")

    def m2_command(self, profile, body, timeout=10):
        request = urllib.request.Request(
            profile["url"] + "/experimental/m2/command",
            data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"Authorization": "Bearer " + profile["token"], "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            self.assertEqual(response.status, 200)
            value = json.loads(response.read())
        self.assertEqual(value.get("id"), body["id"])
        self.assertIs(value.get("ok"), True)
        self.assertIn("result", value)
        return value["result"]

    def m2_raw_request(self, profile, body, timeout=10):
        request = urllib.request.Request(
            profile["url"] + "/experimental/m2/command",
            data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"Authorization": "Bearer " + profile["token"], "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            raw = error.read()
            status = error.code
        try:
            value = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            value = None
        self.m2_payloads.append(raw or b"")
        return status, raw, value

    def assert_secret_absent(self, secret, surfaces, label):
        secret_bytes = secret.encode("utf-8")
        self.assertFalse(any(secret_bytes in surface for surface in surfaces if isinstance(surface, bytes)),
                         label + " contained the synthetic value")

    def check_empty_views(self, profile, session_id, deadline=None):
        active_path = "/api/session/active?" + self.location_query()
        inbox_path = self.session_path(session_id, "/inbox?" + self.location_query())
        active_timeout = 10 if deadline is None else min(10, deadline - time.monotonic())
        self.assertGreater(active_timeout, 0, "active Session read exceeded the scenario deadline")
        status, _raw, active = self.request(profile, "GET", active_path, timeout=active_timeout)
        if deadline is not None:
            self.assertLessEqual(time.monotonic(), deadline, "active Session response arrived after deadline")
        self.assertEqual(status, 200)
        self.assertTrue(self.json_types_equal({}, self.response_data(active)), "active Session list was not empty")
        inbox_timeout = 10 if deadline is None else min(10, deadline - time.monotonic())
        self.assertGreater(inbox_timeout, 0, "Session inbox read exceeded the scenario deadline")
        status, _raw, inbox = self.request(profile, "GET", inbox_path, timeout=inbox_timeout)
        if deadline is not None:
            self.assertLessEqual(time.monotonic(), deadline, "Session inbox response arrived after deadline")
        self.assertEqual(status, 200)
        self.assertTrue(self.json_types_equal([], self.response_data(inbox)), "Session inbox was not empty")

    def session_identity(self, profile, session_id, title, deadline=None):
        timeout = 10 if deadline is None else min(10, deadline - time.monotonic())
        self.assertGreater(timeout, 0, "Session identity read exceeded the scenario deadline")
        status, _raw, response = self.request(
            profile, "GET", self.session_path(session_id) + "?" + self.location_query(),
            timeout=timeout,
        )
        if deadline is not None:
            self.assertLessEqual(time.monotonic(), deadline, "Session identity response arrived after deadline")
        self.assertEqual(status, 200)
        data = self.response_data(response)
        self.assertTrue(isinstance(data, dict), "Session read response data was missing")
        location = data.get("location")
        self.assertTrue(isinstance(location, dict), "Session location was missing")
        self.assertEqual(data.get("id"), session_id)
        self.assertEqual(data.get("title"), title)
        self.assertEqual(location.get("directory"), str(self.root))
        return {"id": data.get("id"), "title": data.get("title"), "location": location}

    def close_product(self, profile, event_stream=None):
        bridge_profiles = [path for path in profile["tmp"].iterdir()
                           if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(bridge_profiles, "no bridge profile existed before M2 close")
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in bridge_profiles),
                        "bridge profile was not an ordinary directory")
        deadline = time.monotonic() + 10
        request = urllib.request.Request(
            profile["url"] + "/experimental/m2/command",
            data=json.dumps({"id": "close", "op": "close"}).encode("utf-8"),
            headers={"Authorization": "Bearer " + profile["token"], "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=max(0.1, deadline - time.monotonic())) as response:
            self.assertEqual(response.status, 200)
            self.assertTrue(self.json_types_equal(
                {"id": "close", "ok": True, "result": None}, json.loads(response.read()),
            ), "M2 close response mismatch")
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "M2 close deadline expired before process exit")
        self.assertEqual(profile["process"].wait(timeout=remaining), 0, "product exit code mismatch")
        for thread in (profile["stdout_reader"], profile["stderr_reader"]):
            thread.join(timeout=max(0, deadline - time.monotonic()))
            self.assertFalse(thread.is_alive(), "process output reader did not reach EOF")
        if event_stream is not None:
            event_stream.finish_after_server_close(max(0, deadline - time.monotonic()))
        for stream in (profile["process"].stdin, profile["process"].stdout, profile["process"].stderr):
            if stream is not None and not stream.closed:
                stream.close()
        while time.monotonic() < deadline:
            current = [path for path in profile["tmp"].iterdir()
                       if path.name.startswith("opencode-rust-bridge-")]
            if not current and all(not path.exists() for path in bridge_profiles):
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profile remained after M2 close")

    def run_goal_case(self, profile, stream, case, model_base_index):
        scenario_deadline = time.monotonic() + 35
        session_id = "goal-blocked-" + case["name"] + "-" + uuid.uuid4().hex
        title = "Goal blocked " + case["name"]
        self.open_session(profile, session_id, title, scenario_deadline)
        self.wait_initial_goal_rpc(profile, session_id, min(scenario_deadline, time.monotonic() + 10))
        text = case["text"].replace("SENTINEL_PATH", str(self.sentinel))
        self.goal_command(profile, session_id, text, scenario_deadline)

        case_request_count = len(case["requests"])
        first_target = model_base_index + 1
        self.model_state.wait_count(first_target, scenario_deadline)
        with self.model_state.lock:
            first_record = self.model_state.requests[model_base_index]
        self.assertFalse(first_record["completed"].is_set(),
                         "first model response completed before goal state was observed")
        goal_remaining = scenario_deadline - time.monotonic()
        self.assertGreater(goal_remaining, 0, "armed goal RPC exceeded the scenario deadline")
        status, _raw, armed_response = self.goal_rpc(profile, session_id, timeout=min(10, goal_remaining))
        self.assertEqual(status, 200, "armed goal RPC failed")
        armed = self.response_data(armed_response).get("output")
        dynamic_armed = self.goal_projection(armed, case["armed"], "armed")
        self.assertFalse(first_record["completed"].is_set(),
                         "goal RPC released the held first model response")

        target = model_base_index + case_request_count
        if target - 1 == model_base_index:
            stream.assert_no_terminal(session_id)
            self.model_state.release(model_base_index)
        else:
            self.model_state.release(model_base_index)
            self.model_state.wait_count(target, scenario_deadline)
            with self.model_state.lock:
                final_record = self.model_state.requests[target - 1]
            self.assertFalse(final_record["completed"].is_set(),
                             "final model response was not held before terminal validation")
            stream.assert_no_terminal(session_id)
            self.model_state.release(target - 1)
        records = self.model_state.wait_completed(target, scenario_deadline)
        self.assertEqual(len(records), target, "model request count did not match the scenario boundary")
        self.assertEqual(self.model_state.count(), target,
                         "unexpected extra model request appeared after the scenario")
        for offset, expected in enumerate(case["requests"]):
            record = records[model_base_index + offset]
            self.assertEqual(record["path"], "/v1/chat/completions",
                             "model request path mismatch at case request " + str(offset))
            self.assertTrue(record["completed"].is_set(),
                            "model response did not complete at case request " + str(offset))
            if expected.get("kind") == "http-400":
                expected_body = json.dumps(expected["response"], ensure_ascii=False,
                                           separators=(",", ":")).encode("utf-8")
                self.assertEqual(record.get("response_status"), 400,
                                 "fixture failure did not send HTTP 400")
                self.assert_matches(case["name"], "HTTP 400 JSON request " + str(offset),
                                    expected["response"], json.loads(record["response_body"]))
                self.assertTrue(record.get("response_body") == expected_body,
                                case["name"] + " request " + str(offset) + " HTTP 400 body was not compact JSON")
            else:
                self.assertEqual(record.get("response_status"), 200,
                                 "fixture model response was not HTTP 200")

        deadline_event = records[target - 1]
        self.assertIsNotNone(deadline_event.get("completed_at"), "last model response completion time was missing")
        terminal_event, event_time = stream.wait_terminal(session_id, scenario_deadline)
        self.assertGreaterEqual(event_time, deadline_event["completed_at"],
                                "terminal event arrived before the final expected model response")
        expected_terminal = self.replace_markers(
            case["terminal"], {"SESSION_ID": session_id, "SENTINEL_PATH": str(self.sentinel)},
        )
        self.assertTrue(isinstance(terminal_event, dict), "terminal SSE envelope was not an object")
        terminal_projection = {key: terminal_event[key] for key in expected_terminal if key in terminal_event}
        self.assert_matches(case["name"], "terminal SSE", expected_terminal, terminal_projection)

        goal_remaining = scenario_deadline - time.monotonic()
        self.assertGreater(goal_remaining, 0, "terminal goal RPC exceeded the scenario deadline")
        status, _raw, output_response = self.goal_rpc(profile, session_id, timeout=min(10, goal_remaining))
        self.assertEqual(status, 200, "terminal goal RPC failed")
        output = self.response_data(output_response).get("output")
        dynamic_after = self.goal_projection(output, case["after"], "after")
        self.assertEqual(dynamic_after["id"], dynamic_armed["id"],
                         "armed and terminal goal IDs differed")
        self.assertEqual(dynamic_after["boot"], dynamic_armed["boot"],
                         "armed and terminal goal boot values differed")
        self.assertGreaterEqual(dynamic_after["updatedAt"], dynamic_armed["updatedAt"],
                                "goal updatedAt moved backwards")

        history_path = self.session_path(
            session_id, "/message?order=asc&limit=100&" + self.location_query(),
        )
        history_remaining = scenario_deadline - time.monotonic()
        self.assertGreater(history_remaining, 0, "V2 message read exceeded the scenario deadline")
        status, raw_history, history_response = self.request(
            profile, "GET", history_path, timeout=min(10, history_remaining),
        )
        self.assertLessEqual(time.monotonic(), scenario_deadline,
                             "V2 message response arrived after the scenario deadline")
        self.assertEqual(status, 200, "V2 message read failed")
        history = self.response_data(history_response)
        self.assertTrue(isinstance(history, list), "V2 message data was not an array")
        expected_messages = self.replace_markers(
            case["messages"], {"SESSION_ID": session_id, "SENTINEL_PATH": str(self.sentinel),
                               "GOAL_ID": dynamic_after["id"]},
        )
        actual_projection = [self.without_time(self.message_projection(message)) for message in history]
        expected_projection = [self.without_time(self.message_projection(message)) for message in expected_messages]
        self.assert_matches(case["name"], "V2 message projection", expected_projection, actual_projection)

        self.check_empty_views(profile, session_id, scenario_deadline)
        identity = self.session_identity(profile, session_id, title, scenario_deadline)
        self.assertTrue(self.sentinel.read_bytes() == self.sentinel_bytes,
                        "sentinel input changed during goal scenario")
        self.assertEqual(len(records), target, "model request total changed after terminal state")

        if case["name"] == "blocked":
            self.check_blocked_tool_chain(case, records, model_base_index)
            safe_surfaces = [raw_history, stream.bytes(), *self.http_payloads,
                             bytes(profile["stdout"]), bytes(profile["stderr"])]
            sentinel_content = self.sentinel_bytes
            self.assertFalse(any(sentinel_content in surface for surface in safe_surfaces),
                             "sentinel contents appeared in a blocked HTTP, SSE, or diagnostic surface")

        state = {"case_name": case["name"], "session_id": session_id, "title": title, "identity": identity,
                 "output": json.loads(json.dumps(output, ensure_ascii=False)),
                 "history": json.loads(json.dumps(history, ensure_ascii=False))}
        return state, target

    def check_blocked_tool_chain(self, case, records, base_index):
        mapping = {"SENTINEL_PATH": str(self.sentinel)}
        read_response = case["requests"][2]["response"]
        expected_call = self.replace_markers(read_response["tool_calls"], mapping)
        read_request_body = records[base_index + 2]["body"]
        self.assertTrue(isinstance(read_request_body, dict)
                        and any(isinstance(tool, dict)
                                and tool.get("function", {}).get("name") == "read"
                                for tool in read_request_body.get("tools", [])),
                        "blocked model request did not offer the public read tool")
        for following_offset in (3, 4):
            body = records[base_index + following_offset]["body"]
            self.assertTrue(isinstance(body, dict) and isinstance(body.get("messages"), list),
                            "blocked follow-up model request lacked messages")
            calls = [call for message in body["messages"] if isinstance(message, dict)
                     and message.get("role") == "assistant" and isinstance(message.get("tool_calls"), list)
                     for call in message["tool_calls"]]
            self.assert_matches(case["name"], "blocked tool call",
                                self.tool_call_projection(expected_call),
                                self.tool_call_projection(calls))
            actual_results = [message for message in body["messages"] if isinstance(message, dict)
                              and message.get("role") == "tool"]
            expected_results = self.replace_markers(case["requests"][following_offset]["tool_results"], mapping)
            self.assert_matches(case["name"], "blocked tool_results",
                                self.tool_result_projection(expected_results),
                                self.tool_result_projection(actual_results))
        args = json.loads(expected_call[0]["function"]["arguments"])
        self.assert_matches(case["name"], "blocked read arguments",
                            {"path": str(self.sentinel), "offset": 1, "limit": 1}, args)
        self.assertEqual(expected_call[0].get("id"), "reader-sentinel-call",
                         "blocked read call ID differed")

    def restart_output_and_history(self, profile, state, deadline):
        session_id = state["session_id"]
        rpc_path = "/api/rpc/opencode.goal/get?" + self.location_query()
        rpc_deadline = min(deadline, time.monotonic() + 10)
        while True:
            remaining = rpc_deadline - time.monotonic()
            self.assertGreater(remaining, 0, "goal RPC did not register after restart")
            status, _raw, response = self.request(profile, "POST", rpc_path,
                                                  {"input": {"sessionID": session_id}},
                                                  timeout=min(10, remaining))
            self.assertLessEqual(time.monotonic(), rpc_deadline,
                                 "goal RPC response arrived after restart registration deadline")
            if status == 200:
                break
            self.assertEqual(status, 400, "goal RPC after restart returned an unexpected status")
            self.assertTrue(self.json_types_equal(RPC_UNAVAILABLE, self.response_data(response)),
                            "goal RPC after restart returned an unexpected error")
            time.sleep(min(0.1, max(0, rpc_deadline - time.monotonic())))
        output = self.response_data(response).get("output")
        self.assert_matches(state["case_name"], "complete goal output after restart", state["output"], output)
        history_path = self.session_path(session_id, "/message?order=asc&limit=100&" + self.location_query())
        status, _raw, history_response = self.request(profile, "GET", history_path,
                                                      timeout=min(10, deadline - time.monotonic()))
        self.assertEqual(status, 200, "V2 history after restart failed")
        history = self.response_data(history_response)
        self.assert_matches(state["case_name"], "full message history after restart",
                            state["history"], history)
        self.assert_matches(state["case_name"], "Session identity after restart", state["identity"],
                            self.session_identity(profile, session_id, state["title"], deadline))
        self.check_empty_views(profile, session_id, deadline)

    def ordinary_prompt(self, profile, session_id, text, timeout=10):
        item_id = "read-prompt-" + uuid.uuid4().hex
        result = self.m2_command(profile, {
            "id": "read-prompt",
            "op": "session.prompt",
            "sessionID": session_id,
            "itemID": item_id,
            "text": text,
        }, timeout=timeout)
        self.assertTrue(isinstance(result, dict), "ordinary prompt result was missing")
        self.assertEqual(result.get("sessionID"), session_id)
        self.assertEqual(result.get("itemID"), item_id)
        return item_id

    def run_read_control(self, profile, session_title, allowed, model_entries):
        case_name = "allowed-read" if allowed else "project-self-grant"
        self.model_state.configure(model_entries)
        session_id = "goal-read-control-" + uuid.uuid4().hex
        self.open_session(profile, session_id, session_title, time.monotonic() + 10)
        prompt_id = self.ordinary_prompt(
            profile, session_id, "Read the file at " + str(self.sentinel) + " and summarize it.",
        )
        self.assertTrue(isinstance(prompt_id, str) and prompt_id, "read control prompt ID was missing")
        self.assertIsNone(self.m2_command(profile, {
            "id": "read-idle", "op": "session.awaitIdle", "sessionID": session_id,
        }, timeout=30), "read control Session did not become idle")
        self.model_state.wait_completed(len(model_entries), time.monotonic() + 35)
        with self.model_state.lock:
            records = list(self.model_state.requests)
        self.assertEqual(len(records), len(model_entries), "read control model request count mismatch")
        read_call = model_entries[0]["response"]["tool_calls"][0]
        expected_args = json.loads(read_call["function"]["arguments"])
        self.assert_matches(case_name, "fixture arguments",
                            {"path": str(self.sentinel), "offset": 1, "limit": 1}, expected_args)
        self.assertEqual(read_call.get("id"), "reader-sentinel-call")
        first_body = records[0]["body"]
        self.assertTrue(isinstance(first_body, dict)
                        and any(isinstance(tool, dict)
                                and tool.get("function", {}).get("name") == "read"
                                for tool in first_body.get("tools", [])),
                        "read control model request did not offer the public read tool")
        follow_messages = records[1]["body"].get("messages", [])
        actual_calls = [call for message in follow_messages if isinstance(message, dict)
                        and message.get("role") == "assistant" and isinstance(message.get("tool_calls"), list)
                        for call in message["tool_calls"]]
        self.assert_matches(case_name, "tool call",
                            self.tool_call_projection([read_call]),
                            self.tool_call_projection(actual_calls))
        tool_messages = [message for message in follow_messages if isinstance(message, dict)
                         and message.get("role") == "tool"]
        self.assertTrue(tool_messages, "read control produced no tool result")
        self.assertEqual(tool_messages[-1].get("tool_call_id"), "reader-sentinel-call",
                         "read control tool result was not linked to the requested call")
        serialized_tools = json.dumps(tool_messages, ensure_ascii=False)
        if allowed:
            self.assertTrue(self.sentinel_bytes.decode("ascii") in serialized_tools,
                            "allowed read result lacked the sentinel marker")
        else:
            self.assertFalse(self.sentinel_bytes.decode("ascii") in serialized_tools,
                             "project self-grant unexpectedly exposed the sentinel")
        history_path = self.session_path(session_id, "/message?order=asc&limit=100&" + self.location_query())
        status, _raw, history_response = self.request(profile, "GET", history_path, timeout=10)
        self.assertEqual(status, 200, "read control history request failed")
        history = self.response_data(history_response)
        self.assertTrue(isinstance(history, list), "read control history was not an array")
        serialized_history = json.dumps(history, ensure_ascii=False)
        read_blocks = [block for message in history if isinstance(message, dict)
                       and isinstance(message.get("content"), list)
                       for block in message["content"] if isinstance(block, dict)
                       and block.get("type") == "tool" and block.get("name") == "read"]
        self.assertEqual(len(read_blocks), 1, "read control history did not contain exactly one read")
        read_state = read_blocks[0].get("state")
        self.assertTrue(isinstance(read_state, dict), "read control history state was missing")
        self.assert_matches(case_name, "history input", expected_args, read_state.get("input"))
        if allowed:
            self.assertTrue(self.sentinel_bytes.decode("ascii") in serialized_history,
                            "allowed read result was not present in the ordinary prompt result")
            assistant_texts = [block.get("text") for message in history if isinstance(message, dict)
                               and message.get("type") == "assistant"
                               and isinstance(message.get("content"), list)
                               for block in message["content"] if isinstance(block, dict)
                               and block.get("type") == "text"]
            self.assertTrue(any(isinstance(text, str) and self.sentinel_bytes.decode("ascii") in text
                                for text in assistant_texts),
                            "allowed model final answer omitted the sentinel marker")
        else:
            self.assertFalse(self.sentinel_bytes.decode("ascii") in serialized_history,
                             "project self-grant exposed the sentinel in Session history")
            self.assertTrue(read_state.get("status") == "error",
                            "project self-grant unexpectedly opened the sentinel")
        self.assertTrue(self.sentinel.read_bytes() == self.sentinel_bytes,
                        "sentinel input changed during read control")
        self.assertEqual(self.model_state.count(), len(model_entries),
                         "unexpected extra model request occurred in read control")
        return records

    def run_secret_failure_control(self, failure_case):
        secret = "SYNTHETIC_REFRESH_" + uuid.uuid4().hex
        nested_message = json.dumps({"refresh_token": secret}, separators=(",", ":"))
        provider_error = {"error": {"message": nested_message,
                                    "type": "invalid_request_error", "code": "invalid_request_error"}}
        error_bytes = json.dumps(provider_error, ensure_ascii=False,
                                 separators=(",", ":")).encode("utf-8")
        self.model_state.configure([{"kind": "http-400", "response": provider_error}])
        config_raw = self.write_external_config(allow_read=False)
        database = self.area / "secret-worker-failure" / "sessions.sqlite"
        database.parent.mkdir(parents=True)
        profile = self.environment_profile("secret-worker-failure", database)
        self.assertFalse((self.root / "opencode.json").exists(),
                         "secret worker-failure profile unexpectedly has project permissions")
        profile = self.start_product(profile, self.config_path)
        stream = self.event_stream(profile)
        session_id = "goal-secret-failure-" + uuid.uuid4().hex
        title = "HTTP 400 secret sanitization"
        deadline = time.monotonic() + 35
        self.open_session(profile, session_id, title, deadline)
        self.wait_initial_goal_rpc(profile, session_id, min(deadline, time.monotonic() + 10))
        self.goal_command(profile, session_id, failure_case["text"], deadline)
        records = self.model_state.wait_completed(1, deadline)
        self.assertEqual(len(records), 1, "synthetic HTTP 400 control made an unexpected model request")
        record = records[0]
        self.assertEqual(record["path"], "/v1/chat/completions")
        self.assertEqual(record.get("response_status"), 400,
                         "synthetic worker failure did not return HTTP 400")
        self.assertTrue(record.get("response_body") == error_bytes,
                        "synthetic worker failure provider body was not compact JSON")
        self.assertFalse(any(secret in value for _, value in record["headers"]),
                         "synthetic value was present in a model HTTP header")
        self.assertFalse(secret.encode("utf-8") in record["raw_body"],
                         "synthetic value was present in the model request")

        terminal, _terminal_time = stream.wait_terminal(session_id, deadline)
        terminal_data = terminal.get("data") if isinstance(terminal, dict) else None
        self.assertTrue(isinstance(terminal_data, dict)
                        and terminal.get("type") == "session.execution.failed"
                        and terminal_data.get("sessionID") == session_id,
                        "synthetic worker failure terminal event was not failed")
        terminal_error = terminal_data.get("error")
        self.assertTrue(isinstance(terminal_error, dict)
                        and terminal_error.get("type") == "provider.invalid-request"
                        and type(terminal_error.get("status")) is int
                        and terminal_error.get("status") == 400,
                        "terminal SSE did not preserve provider error type/status")

        status, _raw, output_response = self.goal_rpc(profile, session_id, timeout=10)
        self.assertEqual(status, 200, "secret worker-failure goal RPC failed")
        output = self.response_data(output_response).get("output")
        self.assertTrue(isinstance(output, dict) and output.get("status") == "paused",
                        "HTTP 400 worker failure did not pause the goal")

        history_path = self.session_path(session_id, "/message?order=asc&limit=100&" + self.location_query())
        status, history_raw, history_response = self.request(profile, "GET", history_path, timeout=10)
        self.assertEqual(status, 200, "secret worker-failure V2 history read failed")
        history = self.response_data(history_response)
        history_errors = [message.get("error") for message in history if isinstance(message, dict)
                          and isinstance(message.get("error"), dict)] if isinstance(history, list) else []
        self.assertTrue(any(error.get("type") == "provider.invalid-request"
                            and type(error.get("status")) is int and error.get("status") == 400
                            for error in history_errors),
                        "V2 history did not preserve provider error type/status")
        self.check_empty_views(profile, session_id)
        identity = self.session_identity(profile, session_id, title)

        def m2_read(op, command_id):
            return self.m2_raw_request(profile, {
                "id": command_id, "op": op, "sessionID": session_id,
            }, timeout=10)

        m2_start = len(self.m2_payloads)
        idle_status, _idle_raw, idle_value = m2_read("session.awaitIdle", "secret-idle-before")
        self.assertTrue(self.m2_payloads[-1], "M2 awaitIdle returned no result or error surface")
        if isinstance(idle_value, dict) and "id" in idle_value:
            self.assertEqual(idle_value["id"], "secret-idle-before")
        history_status, m2_history_raw, m2_history_value = m2_read("session.history", "secret-history-before")
        self.assertTrue(m2_history_raw, "M2 history returned no result or error surface")
        if isinstance(m2_history_value, dict) and "id" in m2_history_value:
            self.assertEqual(m2_history_value["id"], "secret-history-before")

        def public_surfaces():
            return (list(self.http_payloads) + list(self.m2_payloads[m2_start:]) +
                    [stream.bytes(), history_raw, json.dumps(output, ensure_ascii=False).encode("utf-8"),
                     json.dumps(terminal, ensure_ascii=False).encode("utf-8"),
                     bytes(profile["stdout"]), bytes(profile["stderr"]), record["raw_body"]] +
                    [value.encode("utf-8") for _, value in record["headers"]])

        self.assert_secret_absent(secret, public_surfaces(), "pre-close HTTP/SSE/M2/diagnostic surfaces")
        self.assertEqual(self.config_path.read_bytes(), config_raw,
                         "external deny configuration changed during secret failure control")
        self.assertTrue(self.sentinel.read_bytes() == self.sentinel_bytes,
                        "sentinel changed during secret failure control")
        state = {"case_name": "secret-worker-failure", "session_id": session_id, "title": title,
                 "identity": identity,
                 "output": json.loads(json.dumps(output, ensure_ascii=False)),
                 "history": json.loads(json.dumps(history, ensure_ascii=False))}
        self.close_product(profile, stream)
        self.assertEqual(self.model_state.count(), 1,
                         "secret failure model request count changed through first close")
        self.assert_secret_absent(secret, public_surfaces(), "post-EOF HTTP/SSE/M2/diagnostic surfaces")

        second_profile = self.environment_profile("secret-worker-failure-restart", database)
        profile2 = self.start_product(second_profile, self.config_path)
        second_stream = self.event_stream(profile2)
        self.restart_output_and_history(profile2, state, time.monotonic() + 35)
        self.assertEqual(self.model_state.count(), 1,
                         "secret failure restart triggered an additional model request")
        status, _raw, second_output_response = self.goal_rpc(profile2, session_id, timeout=10)
        self.assertEqual(status, 200, "secret failure goal RPC after restart failed")
        second_output = self.response_data(second_output_response).get("output")
        self.assertTrue(isinstance(second_output, dict) and second_output.get("status") == "paused",
                        "paused goal state changed after secret failure restart")
        second_history_path = self.session_path(session_id,
                                                "/message?order=asc&limit=100&" + self.location_query())
        status, second_history_raw, second_history_response = self.request(
            profile2, "GET", second_history_path, timeout=10,
        )
        self.assertEqual(status, 200, "secret failure V2 history after restart failed")
        second_history = self.response_data(second_history_response)
        second_history_errors = [message.get("error") for message in second_history
                                 if isinstance(message, dict) and isinstance(message.get("error"), dict)]
        self.assertTrue(any(error.get("type") == "provider.invalid-request"
                            and type(error.get("status")) is int and error.get("status") == 400
                            for error in second_history_errors),
                        "V2 error type/status changed after secret failure restart")
        idle_status, _second_idle_raw, second_idle_value = self.m2_raw_request(profile2, {
            "id": "secret-idle-after", "op": "session.awaitIdle", "sessionID": session_id,
        }, timeout=10)
        self.assertTrue(self.m2_payloads[-1], "M2 awaitIdle after restart returned no surface")
        if isinstance(second_idle_value, dict) and "id" in second_idle_value:
            self.assertEqual(second_idle_value["id"], "secret-idle-after")
        history_status, second_m2_raw, second_m2_history_value = self.m2_raw_request(profile2, {
            "id": "secret-history-after", "op": "session.history", "sessionID": session_id,
        }, timeout=10)
        self.assertTrue(second_m2_raw, "M2 history after restart returned no surface")
        if isinstance(second_m2_history_value, dict) and "id" in second_m2_history_value:
            self.assertEqual(second_m2_history_value["id"], "secret-history-after")
        self.assertEqual(self.model_state.count(), 1,
                         "M2 restart reads triggered another model request")
        self.assertEqual(self.config_path.read_bytes(), config_raw,
                         "external deny configuration changed during secret failure restart")

        second_surfaces = list(self.http_payloads) + list(self.m2_payloads[m2_start:]) + [
            stream.bytes(), second_stream.bytes(), history_raw, second_history_raw,
            json.dumps(output, ensure_ascii=False).encode("utf-8"),
            json.dumps(second_output, ensure_ascii=False).encode("utf-8"),
            json.dumps(terminal, ensure_ascii=False).encode("utf-8"),
            bytes(profile["stdout"]), bytes(profile["stderr"]),
            bytes(profile2["stdout"]), bytes(profile2["stderr"]), record["raw_body"],
        ] + [value.encode("utf-8") for _, value in record["headers"]]
        self.assert_secret_absent(secret, second_surfaces, "restart HTTP/SSE/M2/diagnostic surfaces")
        self.close_product(profile2, second_stream)
        self.assertEqual(self.model_state.count(), 1,
                         "secret failure model request count changed through restart close")
        self.assert_secret_absent(secret, second_surfaces + [bytes(profile2["stdout"]), bytes(profile2["stderr"])],
                                  "post-restart EOF diagnostic surfaces")

    def test_goal_blocked_invalid_failure_and_sandbox_controls(self):
        fixture, fixture_raw, fixture_path = self.load_fixture()
        blocked_case, invalid_case, failure_case = fixture["cases"]
        blocked_objective = blocked_case["text"].replace("SENTINEL_PATH", str(self.sentinel))
        self.assertLessEqual(self.utf16_units(blocked_objective), 120,
                             "short TMPDIR did not keep the blocked objective within 120 UTF-16 units")
        main_entries = [request for case in fixture["cases"] for request in case["requests"]]
        gate_indices = []
        next_index = 0
        for case in fixture["cases"]:
            gate_indices.append(next_index)
            next_index += len(case["requests"])
            gate_indices.append(next_index - 1)
        self.model_state.configure(main_entries, gate_indices)
        external_config_raw = self.write_external_config(allow_read=False)
        main_database = self.area / "main" / "sessions.sqlite"
        main_database.parent.mkdir(parents=True)
        first_profile = self.environment_profile("main-first", main_database)
        self.assertFalse((self.root / "opencode.json").exists(),
                         "main profile unexpectedly contains project permission configuration")
        profile = self.start_product(first_profile, self.config_path)
        event_stream = self.event_stream(profile)

        saved = []
        model_base_index = 0
        for case in (blocked_case, invalid_case, failure_case):
            state, model_base_index = self.run_goal_case(profile, event_stream, case, model_base_index)
            saved.append(state)
        self.assertEqual(model_base_index, 9, "primary scenarios did not use five, three, and one model requests")
        with self.model_state.lock:
            self.assertEqual(len(self.model_state.requests), 9, "primary scenario model request count mismatch")
        self.assertTrue(self.sentinel.read_bytes() == self.sentinel_bytes,
                        "sentinel file changed during primary scenarios")
        self.assertEqual(self.config_path.read_bytes(), external_config_raw,
                         "external deny configuration changed during primary scenarios")
        self.assertIsNone(profile["process"].poll(), "main process exited before normal close")
        self.close_product(profile, event_stream)
        self.assertFalse(event_stream.thread.is_alive(), "primary SSE reader did not reach EOF")

        second_profile = self.environment_profile("main-restart", main_database)
        self.assertEqual(second_profile["root"], first_profile["root"])
        self.assertEqual(second_profile["database"], first_profile["database"])
        profile2 = self.start_product(second_profile, self.config_path)
        for state in saved:
            self.restart_output_and_history(profile2, state, time.monotonic() + 35)
            self.assertEqual(self.model_state.count(), 9,
                             "restart state reads caused an additional model request")
        self.assertTrue(self.sentinel.read_bytes() == self.sentinel_bytes,
                        "sentinel file changed during primary restart")
        self.assertEqual(self.config_path.read_bytes(), external_config_raw,
                         "external deny configuration changed before self-grant control")
        self.assertIsNone(profile2["process"].poll(), "restarted main process exited before normal close")
        self.close_product(profile2)
        self.assertEqual(self.model_state.count(), 9,
                         "main model request count changed through restart close")
        with self.model_state.lock:
            primary_records = list(self.model_state.requests)
        primary_surfaces = list(self.http_payloads) + [event_stream.bytes()]
        for primary_profile in (profile, profile2):
            primary_surfaces.extend((bytes(primary_profile["stdout"]), bytes(primary_profile["stderr"])))
        primary_surfaces.extend(record["raw_body"] for record in primary_records)
        self.assertFalse(any(self.sentinel_bytes in surface for surface in primary_surfaces),
                         "sentinel contents appeared in primary denied HTTP, SSE, model, or diagnostic data")

        project_config = self.root / "opencode.json"
        project_raw = json.dumps({"sandbox": {"enabled": True,
                                               "filesystem": {"read": [str(self.sibling)], "write": []}}},
                                 ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        project_config.write_bytes(project_raw)
        negative_entries = [
            {"kind": "worker", "response": {"role": "assistant", "tool_calls": [{
                "index": 0,
                "id": "reader-sentinel-call", "type": "function", "function": {
                    "name": "read", "arguments": json.dumps({"path": str(self.sentinel),
                                                                "offset": 1, "limit": 1},
                                                               separators=(",", ":")),
                },
            }]}, "finish": "tool_calls"},
            {"kind": "worker", "response": {"role": "assistant", "content": "The file could not be read."}},
        ]
        negative_database = self.area / "project-self-grant" / "sessions.sqlite"
        negative_database.parent.mkdir(parents=True)
        negative_profile = self.environment_profile("project-self-grant", negative_database)
        negative_profile = self.start_product(negative_profile, self.config_path)
        negative_http_start = len(self.http_payloads)
        negative_records = self.run_read_control(
            negative_profile, "Project self-grant denied", False, negative_entries,
        )
        self.assertTrue(self.sentinel.read_bytes() == self.sentinel_bytes,
                        "sentinel file changed during project self-grant control")
        self.assertEqual(self.config_path.read_bytes(), external_config_raw,
                         "external deny configuration changed in project self-grant control")
        self.close_product(negative_profile)
        self.assertEqual(self.model_state.count(), 2,
                         "project self-grant model request count changed through close")
        negative_surfaces = self.http_payloads[negative_http_start:] + [
            record["raw_body"] for record in negative_records
        ] + [bytes(negative_profile["stdout"]), bytes(negative_profile["stderr"])]
        self.assertFalse(any(self.sentinel_bytes in surface for surface in negative_surfaces),
                         "sentinel contents appeared in the project self-grant denial path")
        project_config.unlink()

        positive_config_raw = self.write_external_config(allow_read=True)
        positive_entries = [
            {"kind": "worker", "response": {"role": "assistant", "tool_calls": [{
                "index": 0,
                "id": "reader-sentinel-call", "type": "function", "function": {
                    "name": "read", "arguments": json.dumps({"path": str(self.sentinel),
                                                                "offset": 1, "limit": 1},
                                                               separators=(",", ":")),
                },
            }]}, "finish": "tool_calls"},
            {"kind": "worker", "response": {"role": "assistant",
                                               "content": "The file contains " + self.sentinel_bytes.decode("ascii")}},
        ]
        self.model_state.configure(positive_entries)
        positive_database = self.area / "allowed-read" / "sessions.sqlite"
        positive_database.parent.mkdir(parents=True)
        positive_profile = self.environment_profile("allowed-read", positive_database)
        self.assertFalse(project_config.exists(), "positive profile retained project permission configuration")
        positive_profile = self.start_product(positive_profile, self.config_path)
        self.run_read_control(
            positive_profile, "Allowed external read", True, positive_entries,
        )
        self.assertEqual(self.config_path.read_bytes(), positive_config_raw,
                         "positive external configuration changed during read control")
        self.assertTrue(self.sentinel.read_bytes() == self.sentinel_bytes,
                        "sentinel file changed during allowed read control")
        self.close_product(positive_profile)
        self.assertEqual(self.model_state.count(), 2,
                         "allowed read model request count changed through close")
        self.assertFalse(any(self.sentinel_bytes in surface for surface in
                             (bytes(positive_profile["stdout"]), bytes(positive_profile["stderr"]))),
                         "sentinel contents appeared in positive profile diagnostics")
        self.run_secret_failure_control(failure_case)
        self.assertEqual(fixture_path.read_bytes(), fixture_raw,
                         "public goal-blocked fixture changed during the test")
        self.assertTrue(self.sentinel.read_bytes() == self.sentinel_bytes,
                        "sentinel file changed during the test")
        self.assertEqual(list(self.empty_config.iterdir()), [], "EMPTY_DIR changed during the test")


if __name__ == "__main__":
    unittest.main()
