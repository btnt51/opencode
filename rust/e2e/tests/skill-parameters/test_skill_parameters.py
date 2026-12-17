"""Public skill and command payload validation checks."""

import base64
import hashlib
import http.server
import json
import os
import queue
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


CASES_SHA256 = "1de3a435bb05de28572dbb08badfa9b972e84e812ddac04c076f47277da2adfd"
EXPECTED_CASE_COUNT = 44
NEGATIVE_CASE_COUNT = 38
POSITIVE_CASES = {
    ("command", "delivery_null"),
    ("command", "empty_text"),
    ("command", "steer"),
    ("command", "queue"),
    ("skill", "resume_null"),
    ("skill", "skill_deferred"),
}
PARAM_SKILL_TEXT = "PARAM_SKILL_BODY\n"
ALT_SKILL_TEXT = "PARAM_SKILL_TWO_BODY\n"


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
        model = body.get("model", "fixture-model")
        first = {
            "id": "m5-params-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": "PARAMS_DONE"},
                         "finish_reason": None}],
        }
        terminal = {
            "id": "m5-params-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        }
        payload = (b"data: " + json.dumps(first).encode() + b"\n\n" + b"data: "
                   + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        completed.set()


class SkillParametersTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-skill-parameters-")
        self.root = Path(self.temp.name).resolve()
        self.process = None
        self.output_thread = None
        self.stdout = None
        self.model = ModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        if self.output_thread is not None:
            self.output_thread.join(timeout=2)
        self.model.shutdown()
        self.model.server_close()
        self.model_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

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

    def start_product(self, cases):
        control = self.root / "control"
        project = self.root / "project"
        tmp = control / "tmp"
        home = control / "home"
        xdg = {name: control / name for name in ("xdg-config", "xdg-data", "xdg-cache", "xdg-state")}
        instructions = control / "instructions"
        config_dir = control / "config-dir"
        skill_root = config_dir / "skills"
        for path in (control, project, tmp, home, *xdg.values(), instructions,
                     skill_root / "params-one", skill_root / "params-two"):
            path.mkdir(parents=True, exist_ok=True)
        self.assertEqual(list(project.iterdir()), [], "parameter test project root must be empty")
        self.assertEqual(list(instructions.iterdir()), [], "instruction-config must be empty")
        main_skill = (skill_root / "params-one" / "SKILL.md")
        main_skill.write_bytes(b"---\nname: Param skill\ndescription: Param validation fixture\n---\nPARAM_SKILL_BODY\n")
        alt_skill = skill_root / "params-two" / "SKILL.md"
        alt_skill.write_bytes(b"---\nname: Param skill two\ndescription: Alternate parameter fixture\n---\nPARAM_SKILL_TWO_BODY\n")
        self.assertTrue(main_skill.read_bytes().endswith(b"\n"), "main skill fixture must end in LF")
        self.assertTrue(alt_skill.read_bytes().endswith(b"\n"), "alternate skill fixture must end in LF")
        config = control / "config.json"
        config.write_text(json.dumps({"commands": {
            "fixture-params": {"template": "PARAMETERS_ACCEPTED"},
            "fixture-params-alt": {"template": "ALT_PARAMETERS_ACCEPTED"},
        }}), encoding="utf-8")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        command = [
            str(binary), "serve", "--port", "0", "--db", str(control / "session.sqlite"),
            "--directory", str(project), "--base-url",
            "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "none",
            "--max-steps", "2", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(instructions),
        ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home), "XDG_CONFIG_HOME": str(xdg["xdg-config"]),
            "XDG_DATA_HOME": str(xdg["xdg-data"]), "XDG_CACHE_HOME": str(xdg["xdg-cache"]),
            "XDG_STATE_HOME": str(xdg["xdg-state"]), "TMPDIR": str(tmp),
            "OPENCODE_CONFIG": str(config), "OPENCODE_CONFIG_DIR": str(config_dir),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        self.process = subprocess.Popen(command, cwd=project, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.stdout = queue.Queue()
        self.output_thread = threading.Thread(target=self.read_output, daemon=True)
        self.output_thread.start()
        ready = None
        ready_deadline = time.monotonic() + 70
        while time.monotonic() < ready_deadline:
            event = self.next_output(timeout=max(0.01, ready_deadline - time.monotonic()))
            if event.get("event") == "ready":
                ready = event
                break
        self.assertTrue(isinstance(ready, dict) and ready.get("event") == "ready",
                        "serve did not emit ready")
        self.assertTrue(isinstance(ready.get("url"), str), "serve ready URL is missing")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertIn(parsed.scheme, ("http", "https"))
        self.http_base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.project = project
        self.tmp = tmp
        self.config_dir = config_dir
        self.token = token
        self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
        self.cases = cases

    def read_output(self):
        try:
            for line in self.process.stdout:
                try:
                    self.stdout.put(json.loads(line))
                except json.JSONDecodeError:
                    self.stdout.put({"event": "non-json-output"})
        finally:
            self.stdout.put(None)

    def next_output(self, timeout=30):
        try:
            item = self.stdout.get(timeout=timeout)
        except queue.Empty as error:
            raise AssertionError("product event did not arrive before deadline") from error
        if item is None:
            raise AssertionError("product output reached EOF before expected event")
        return item

    def load_cases(self):
        path = self.required_path("OPENCODE_TEST_PARAMS_CASES")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), CASES_SHA256,
                         "public parameter cases SHA-256 mismatch")
        cases = json.loads(raw)
        self.assertTrue(isinstance(cases, list) and len(cases) == EXPECTED_CASE_COUNT,
                        "public parameter case array shape mismatch")
        return cases

    def api_request(self, method, path, body=None, raw_body=None, timeout=10):
        headers = {"Authorization": self.basic}
        payload = raw_body
        if body is not None:
            payload = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.http_base + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                parsed = json.loads(raw) if raw else None
                return response.status, raw, parsed
        except urllib.error.HTTPError as error:
            raw = error.read()
            parsed = json.loads(raw) if raw else None
            return error.code, raw, parsed

    def location_query(self):
        return urllib.parse.urlencode({"location[directory]": str(self.project)})

    def get_json(self, path, timeout=10):
        status, _raw, parsed = self.api_request("GET", path, timeout=timeout)
        self.assertEqual(status, 200, "public read API request failed")
        return parsed

    def data(self, response):
        return response.get("data", response) if isinstance(response, dict) else response

    def create_session(self, suffix, timeout=10):
        self.assertGreater(timeout, 0, "session creation exceeded the positive watchdog")
        status, _raw, response = self.api_request("POST", "/api/session?" + self.location_query(),
                                                  body={"location": {"directory": str(self.project)}},
                                                  timeout=timeout)
        self.assertIn(status, (200, 201), "public Session creation failed")
        values = self.data(response)
        session_id = values.get("id") if isinstance(values, dict) else None
        self.assertTrue(isinstance(session_id, str) and session_id, "public Session ID is missing")
        return session_id

    def endpoint_for(self, operation, session_id):
        if operation == "command":
            return "/api/session/" + urllib.parse.quote(session_id, safe="") + "/command?" + self.location_query()
        return "/api/experimental/session/" + urllib.parse.quote(session_id, safe="") \
            + "/skill?" + self.location_query()

    def case_payload_bytes(self, payload):
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()

    def run_case_request(self, case, session_id, timeout=10):
        self.assertGreater(timeout, 0, "parameter request exceeded the positive watchdog")
        expected_payload = case.get("payload")
        raw = b"null" if expected_payload is None else self.case_payload_bytes(expected_payload)
        status, response_bytes, parsed = self.api_request(
            "POST", self.endpoint_for(case["operation"], session_id), raw_body=raw, timeout=timeout,
        )
        self.assertEqual(status, case["http"], "public operation status mismatch for case " + case["case"])
        if status == 204:
            self.assertEqual(response_bytes, b"", "204 operation returned a body for case " + case["case"])
            return
        expected = case["body"]
        self.assertTrue(self.json_types_equal(expected, parsed),
                        "public error body mismatch for case " + case["case"])

    def get_messages(self, session_id, timeout=10):
        return self.get_json("/api/session/" + urllib.parse.quote(session_id, safe="")
                             + "/message?order=asc&limit=100&" + self.location_query(), timeout=timeout)

    def get_inbox(self, session_id, timeout=10):
        return self.get_json("/api/session/" + urllib.parse.quote(session_id, safe="")
                             + "/inbox?" + self.location_query(), timeout=timeout)

    def get_active(self, timeout=10):
        return self.get_json("/api/session/active?" + self.location_query(), timeout=timeout)

    def side_effect_snapshot(self, session_id):
        with self.model.lock:
            model_requests = len(self.model.requests)
        return [self.get_messages(session_id), self.get_inbox(session_id), self.get_active(), model_requests]

    def model_request_count(self):
        with self.model.lock:
            return len(self.model.requests)

    def wait_model_request(self, previous_count, timeout=20):
        self.assertGreater(timeout, 0, "model response wait exceeded the positive watchdog")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self.model.lock:
                count = len(self.model.requests)
                request = self.model.requests[-1] if count > previous_count else None
            if request is not None:
                self.assertEqual(count, previous_count + 1,
                                 "one positive operation produced multiple model requests")
                remaining = deadline - time.monotonic()
                if request["completed"].wait(max(0, remaining)):
                    return request
                break
            time.sleep(0.02)
        self.fail("synthetic model request did not complete before deadline")

    def wait_idle(self, timeout=20, deadline=None):
        deadline = deadline or (time.monotonic() + timeout)
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "active-session wait exceeded the watchdog")
            status, _raw, response = self.api_request(
                "GET", "/api/session/active?" + self.location_query(),
                timeout=remaining,
            )
            self.assertEqual(status, 200, "public active-session read failed")
            active = self.data(response)
            if isinstance(active, dict) and active == {}:
                return
            time.sleep(0.03)
        self.fail("active Sessions did not become idle before deadline")

    def assert_completed_history(self, session_id, require_user=True, deadline=None):
        self.wait_idle(deadline=deadline)
        remaining = deadline - time.monotonic() if deadline is not None else 10
        self.assertGreater(remaining, 0, "positive history read exceeded the shared watchdog")
        messages = self.get_messages(session_id, timeout=remaining)
        values = self.data(messages)
        self.assertTrue(isinstance(values, list), "public message history data is not a list")
        if require_user:
            self.assertTrue(any(isinstance(message, dict) and message.get("type") == "user"
                                for message in values), "completed operation did not save its user message")
        final = [message for message in values if isinstance(message, dict)
                 and message.get("type") == "assistant" and message.get("finish") == "stop"
                 and any(block.get("type") == "text" and block.get("text") == "PARAMS_DONE"
                         for block in message.get("content", []) if isinstance(block, dict))]
        self.assertTrue(final, "completed operation did not save PARAMS_DONE")
        return values

    def assert_skill_message(self, messages, skill_id, skill_name, skill_text):
        values = self.data(messages)
        matches = [message for message in values if isinstance(message, dict)
                   and message.get("type") == "skill" and message.get("skill") == skill_id]
        self.assertEqual(len(matches), 1, "public history did not contain exactly one selected skill message")
        self.assertEqual(matches[0].get("name"), skill_name)
        self.assertEqual(matches[0].get("text"), skill_text)

    def close_product(self, timeout=10):
        profiles = self.capture_bridge_profiles()
        request = urllib.request.Request(self.http_base + "/experimental/m2/command",
                                         data=json.dumps({"id": "close", "op": "close"}).encode(),
                                         headers={"Authorization": "Bearer " + self.token,
                                                  "Content-Type": "application/json"}, method="POST")
        started = time.monotonic()
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            self.assertEqual(response.status, 200, "Native close status mismatch")
        self.assertEqual(json.loads(body), {"id": "close", "ok": True, "result": None})
        deadline = started + timeout
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "Native close deadline expired before product exit")
        self.assertEqual(self.process.wait(timeout=remaining), 0, "product exit status mismatch")
        self.output_thread.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.output_thread.is_alive(), "product output reader did not reach EOF")
        self.wait_profiles_removed(profiles, deadline)
        self.assertLessEqual(time.monotonic() - started, timeout, "Native close exceeded ten seconds")

    def capture_bridge_profiles(self):
        profiles = [path for path in self.tmp.iterdir() if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(profiles, "no bridge profile existed before Native close")
        for path in profiles:
            self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
            self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
        return profiles

    def wait_profiles_removed(self, profiles, deadline):
        while time.monotonic() < deadline:
            current = [path for path in self.tmp.iterdir()
                       if path.name.startswith("opencode-rust-bridge-")]
            if not current and all(not profile.exists() for profile in profiles):
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profile remained after Native close")

    def test_public_payload_matrix_and_effects(self):
        cases = self.load_cases()
        self.assertEqual(len({(case["operation"], case["case"]) for case in cases}), EXPECTED_CASE_COUNT,
                         "public case identifiers were not unique")
        self.start_product(cases)

        commands = self.data(self.get_json("/api/command?" + self.location_query()))
        skills = self.data(self.get_json("/api/skill?" + self.location_query()))
        self.assertTrue(any(item.get("name") == "fixture-params" for item in commands),
                        "fixture-params command was not discovered")
        self.assertTrue(any(item.get("name") == "fixture-params-alt" for item in commands),
                        "alternate public command was not discovered")
        self.assertTrue(any(item.get("id") == "params-one" for item in skills),
                        "params-one skill was not discovered")
        self.assertTrue(any(item.get("id") == "params-two" for item in skills),
                        "alternate public skill was not discovered")

        rejected = [case for case in cases if case["http"] in (400, 404)]
        successful = [case for case in cases if case["http"] == 204]
        self.assertEqual(len(rejected), NEGATIVE_CASE_COUNT)
        self.assertEqual({(case["operation"], case["case"]) for case in successful}, POSITIVE_CASES)
        idle_session = self.create_session("negative-matrix")
        for case in rejected:
            before = self.side_effect_snapshot(idle_session)
            self.run_case_request(case, idle_session)
            after = self.side_effect_snapshot(idle_session)
            self.assertTrue(self.json_types_equal(before, after),
                            "rejected payload changed public side effects for " + case["case"])

        commands_success = [case for case in successful if case["operation"] == "command"]
        skills_success = [case for case in successful if case["operation"] == "skill"]
        self.assertEqual(len(commands_success), 4)
        self.assertEqual(len(skills_success), 2)
        positive_deadline = time.monotonic() + 35
        for index, case in enumerate(commands_success):
            remaining = positive_deadline - time.monotonic()
            self.assertGreater(remaining, 0, "positive operation watchdog expired")
            session_id = self.create_session("command-positive-" + str(index), timeout=remaining)
            before_count = self.model_request_count()
            self.run_case_request(case, session_id, timeout=positive_deadline - time.monotonic())
            self.wait_model_request(before_count, timeout=positive_deadline - time.monotonic())
            self.assert_completed_history(session_id, deadline=positive_deadline)
            self.assertEqual(self.model_request_count(), before_count + 1,
                             "command case produced an extra model request")

        for case in skills_success:
            remaining = positive_deadline - time.monotonic()
            self.assertGreater(remaining, 0, "positive operation watchdog expired")
            session_id = self.create_session("skill-positive-" + case["case"], timeout=remaining)
            before_count = self.model_request_count()
            self.run_case_request(case, session_id, timeout=positive_deadline - time.monotonic())
            if case["case"] == "resume_null":
                self.wait_model_request(before_count, timeout=positive_deadline - time.monotonic())
                messages = self.assert_completed_history(session_id, require_user=False,
                                                         deadline=positive_deadline)
                self.assert_skill_message(messages, "params-one", "Param skill", PARAM_SKILL_TEXT)
                self.assertEqual(self.model_request_count(), before_count + 1,
                                 "resume_null produced an extra model request")
                self.assertEqual(self.data(self.get_inbox(session_id)), [],
                                 "resume_null left an inbox item after completion")
            else:
                self.wait_idle(deadline=positive_deadline)
                self.assertEqual(self.model_request_count(), before_count,
                                 "skill_deferred unexpectedly invoked the model")
                remaining = positive_deadline - time.monotonic()
                self.assertGreater(remaining, 0, "positive operation watchdog expired")
                self.assertEqual(self.data(self.get_inbox(session_id, timeout=remaining)), [],
                                 "skill_deferred did not leave an empty inbox")
                self.assertGreater(positive_deadline - time.monotonic(), 0,
                                   "positive operation watchdog expired before deferred history")
                messages = self.get_messages(session_id,
                                             timeout=positive_deadline - time.monotonic())
                self.assert_skill_message(messages, "params-one", "Param skill", PARAM_SKILL_TEXT)

        remaining = positive_deadline - time.monotonic()
        self.assertGreater(remaining, 0, "positive operation watchdog expired")
        alt_command_session = self.create_session("alternate-command", timeout=remaining)
        before_count = self.model_request_count()
        status, raw, _ = self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(alt_command_session, safe="")
            + "/command?" + self.location_query(),
            body={"name": "fixture-params-alt", "text": "alternate"},
            timeout=positive_deadline - time.monotonic(),
        )
        self.assertEqual(status, 204, "alternate public command was not accepted")
        self.assertEqual(raw, b"")
        self.wait_model_request(before_count, timeout=positive_deadline - time.monotonic())
        self.assert_completed_history(alt_command_session, deadline=positive_deadline)
        self.assertEqual(self.model_request_count(), before_count + 1,
                         "alternate command produced an extra model request")

        remaining = positive_deadline - time.monotonic()
        self.assertGreater(remaining, 0, "positive operation watchdog expired")
        alt_skill_session = self.create_session("alternate-skill", timeout=remaining)
        before_count = self.model_request_count()
        status, raw, _ = self.api_request(
            "POST", "/api/experimental/session/" + urllib.parse.quote(alt_skill_session, safe="")
            + "/skill?" + self.location_query(),
            body={"id": "params-two", "resume": True},
            timeout=positive_deadline - time.monotonic(),
        )
        self.assertEqual(status, 204, "alternate public skill was not accepted")
        self.assertEqual(raw, b"")
        self.wait_model_request(before_count, timeout=positive_deadline - time.monotonic())
        messages = self.assert_completed_history(alt_skill_session, require_user=False,
                                                 deadline=positive_deadline)
        self.assert_skill_message(messages, "params-two", "Param skill two", ALT_SKILL_TEXT)
        self.assertEqual(self.model_request_count(), before_count + 1,
                         "alternate skill produced an extra model request")

        self.close_product()

if __name__ == "__main__":
    unittest.main()
