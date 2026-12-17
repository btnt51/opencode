"""Public skill and command priority checks."""

import base64
import contextlib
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


PRIORITY_CASES_SHA256 = "0602994d910ee661de8acb6dfbf91a237310aa1ffec9f90f137e5e6c38b56308"
PRIORITY_DONE = "PRIORITY_DONE"
EXPECTED_CASE_IDS = [
    "unknown-command", "unknown-skill", "policy-denied", "legacy-denied",
    "unknown-agent", "denied-attachment", "command-winner", "skill-winner",
]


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
        chunks = [
            {"id": "m5-priority-model", "object": "chat.completion.chunk", "created": 1,
             "model": model,
             "choices": [{"index": 0, "delta": {"role": "assistant", "content": PRIORITY_DONE},
                          "finish_reason": None}]},
            {"id": "m5-priority-model", "object": "chat.completion.chunk", "created": 1,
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


class SkillPriorityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-skill-priority-")
        self.area = Path(self.temp.name).resolve()
        self.processes = []
        self.readers = []
        self.model = ModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()

    def tearDown(self):
        for process in self.processes:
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
        for reader in self.readers:
            reader.join(timeout=2)
        self.model.shutdown()
        self.model.server_close()
        self.model_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def load_cases(self):
        path = self.required_path("OPENCODE_TEST_PRIORITY_CASES")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PRIORITY_CASES_SHA256,
                         "public priority cases SHA-256 mismatch")
        values = json.loads(raw)
        self.assertTrue(isinstance(values, list) and len(values) == 8,
                        "public priority cases must contain eight records")
        self.assertEqual([item.get("case") for item in values], EXPECTED_CASE_IDS,
                         "public priority case order mismatch")
        for item in values:
            self.assertEqual(set(item), {"operation", "case", "payload", "http", "body"},
                             "public priority record fields mismatch")
        return values

    def profile(self, name):
        root = self.area / name
        project = root / "project"
        control = root / "control"
        tmp = control / "tmp"
        home = control / "home"
        xdg_config = control / "xdg-config"
        xdg_data = control / "xdg-data"
        xdg_cache = control / "xdg-cache"
        xdg_state = control / "xdg-state"
        config_dir = root / "CONFIG_DIR"
        late_dir = root / "LATE_DIR"
        instructions = control / "instructions"
        for path in (project, tmp, home, xdg_config, xdg_data, xdg_cache, xdg_state,
                     config_dir, late_dir, instructions):
            path.mkdir(parents=True, exist_ok=True)
        return {
            "root": root,
            "project": project,
            "control": control,
            "tmp": tmp,
            "home": home,
            "config_dir": config_dir,
            "late_dir": late_dir,
            "instructions": instructions,
            "xdg_config": xdg_config,
            "xdg_data": xdg_data,
            "xdg_cache": xdg_cache,
            "xdg_state": xdg_state,
        }

    def write_skill(self, origin, skill_id, name, body):
        path = origin / skill_id / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = ("---\nname: " + name + "\ndescription: " + name + " description\n---\n"
               + body + "\n").encode("utf-8")
        path.write_bytes(raw)
        self.assertEqual(path.read_bytes(), raw, "skill fixture bytes changed during setup")
        self.assertTrue(raw.endswith(b"\n"), "skill fixture must end with LF")
        return path.resolve()

    def write_primary_fixtures(self, profile):
        commands = {
            "commands": {
                "collision": {"template": "EARLY_COMMAND", "description": "Early command"},
                "failure-fixture": {"agent": "missing-fixture-agent", "template": "MUST_NOT_BE_ADMITTED",
                                    "description": "Agent failure"},
                "after-command": {"template": "AFTER", "description": "After command"},
            },
        }
        (profile["config_dir"] / "opencode.json").write_text(json.dumps(commands), encoding="utf-8")
        command_file = profile["config_dir"] / "commands" / "collision.md"
        command_file.parent.mkdir(parents=True, exist_ok=True)
        command_file.write_bytes(b"---\ndescription: Late command\n---\nLATE_COMMAND\n")
        self.assertEqual(command_file.read_bytes(), b"---\ndescription: Late command\n---\nLATE_COMMAND\n")

        skills_root = profile["config_dir"] / "skills"
        for skill_id, name, body in (
            ("collision-skill", "Early skill", "EARLY_SKILL"),
            ("zz-end", "End skill", "END_SKILL"),
            ("blocked-skill", "Denied skill", "DENIED_SKILL_BODY"),
            ("blocked-other", "Allowed skill", "ALLOWED_SKILL_BODY"),
            ("legacy-hidden", "Legacy hidden", "LEGACY_DENIED_BODY"),
        ):
            self.write_skill(skills_root, skill_id, name, body)
        late_skill = self.write_skill(profile["late_dir"], "collision-skill", "Late skill", "LATE_SKILL")

        external_config = {
            "skills": [str(profile["late_dir"])],
            "policies": [
                {"action": "skill.use", "resource": "blocked-*", "effect": "allow"},
                {"action": "skill.use", "resource": "blocked-skill", "effect": "deny"},
                {"action": "integration.use", "resource": "skill:legacy-hidden", "effect": "deny"},
            ],
        }
        external_path = profile["root"] / "external-config.json"
        external_path.write_text(json.dumps(external_config), encoding="utf-8")
        project_config = {"policies": [{"action": "skill.use", "resource": "blocked-skill", "effect": "allow"}]}
        (profile["project"] / "opencode.json").write_text(json.dumps(project_config), encoding="utf-8")
        return external_path, late_skill

    def write_secondary_fixtures(self, profile):
        config_dir = profile["config_dir"]
        late_dir = profile["late_dir"]
        (config_dir / "opencode.json").write_text(json.dumps({
            "commands": {"independent-command": {"template": "EARLY_INDEPENDENT"}},
        }), encoding="utf-8")
        command_file = config_dir / "commands" / "independent-command.md"
        command_file.parent.mkdir(parents=True, exist_ok=True)
        command_file.write_bytes(b"---\ndescription: Independent late command\n---\nINDEPENDENT_LATE_COMMAND\n")
        self.write_skill(config_dir / "skills", "independent-skill", "Independent early skill",
                         "INDEPENDENT_EARLY_SKILL")
        late_skill = self.write_skill(late_dir, "independent-skill", "Independent late skill",
                                      "INDEPENDENT_LATE_SKILL")
        external_path = profile["root"] / "external-config.json"
        external_path.write_text(json.dumps({"skills": [str(late_dir)]}), encoding="utf-8")
        return external_path, late_skill

    def start_serve(self, profile, external_config):
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        command = [
            str(binary), "serve", "--port", "0", "--db", str(profile["control"] / "session.sqlite"),
            "--directory", str(profile["project"]), "--base-url",
            "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "none",
            "--max-steps", "2", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(profile["instructions"]),
        ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(profile["home"]),
            "XDG_CONFIG_HOME": str(profile["xdg_config"]),
            "XDG_DATA_HOME": str(profile["xdg_data"]),
            "XDG_CACHE_HOME": str(profile["xdg_cache"]),
            "XDG_STATE_HOME": str(profile["xdg_state"]),
            "TMPDIR": str(profile["tmp"]),
            "OPENCODE_CONFIG": str(external_config),
            "OPENCODE_CONFIG_DIR": str(profile["config_dir"]),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        process = subprocess.Popen(command, cwd=profile["project"], env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.processes.append(process)
        output = queue.Queue()

        def read_output():
            try:
                for line in process.stdout:
                    try:
                        output.put(json.loads(line))
                    except json.JSONDecodeError:
                        output.put({"event": "non-json-output"})
            finally:
                output.put(None)

        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()
        self.readers.append(reader)
        deadline = time.monotonic() + 70
        ready = None
        while time.monotonic() < deadline:
            try:
                event = output.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("serve ready event exceeded 70 seconds") from error
            if event is None:
                self.fail("serve exited before ready")
            if event.get("event") == "ready":
                ready = event
                break
        self.assertTrue(isinstance(ready, dict) and ready.get("url"), "serve ready URL is missing")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertEqual(parsed.scheme, "http")
        self.assertEqual(parsed.hostname, "127.0.0.1", "serve URL was not loopback")
        return {
            "url": ready["url"].rstrip("/"),
            "token": token,
            "basic": "Basic " + base64.b64encode(("opencode:" + token).encode()).decode(),
            "process": process,
            "reader": reader,
        }

    @contextlib.contextmanager
    def serving(self, profile, external_config):
        session = self.start_serve(profile, external_config)
        try:
            yield session
        except BaseException:
            raise
        else:
            self.assertIsNone(session["process"].poll(),
                              "server exited before the successful Native close sequence")
            self.close_serve(session, profile)

    def close_serve(self, session, profile):
        profiles = [path for path in profile["tmp"].iterdir()
                    if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(profiles, "no bridge profile existed before Native close")
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in profiles),
                        "bridge profile was not an ordinary directory")
        started = time.monotonic()
        deadline = started + 10
        request = urllib.request.Request(
            session["url"] + "/experimental/m2/command",
            data=json.dumps({"id": "close", "op": "close"}).encode(),
            headers={"Authorization": "Bearer " + session["token"], "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=max(0.1, deadline - time.monotonic())) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"id": "close", "ok": True, "result": None})
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "close deadline expired before product exit")
        self.assertEqual(session["process"].wait(timeout=remaining), 0, "server exit code mismatch")
        session["reader"].join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(session["reader"].is_alive(), "server stdout reader did not reach EOF")
        while time.monotonic() < deadline:
            current = [path for path in profile["tmp"].iterdir()
                       if path.name.startswith("opencode-rust-bridge-")]
            if not current and all(not path.exists() for path in profiles):
                self.assertLessEqual(time.monotonic() - started, 10)
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profile remained after close")

    def request(self, session, method, path, body=None, raw_body=None, timeout=10):
        headers = {"Authorization": session["basic"]}
        payload = raw_body
        if body is not None:
            payload = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(session["url"] + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                parsed = json.loads(raw) if raw else None
                return response.status, raw, parsed
        except urllib.error.HTTPError as error:
            raw = error.read()
            parsed = json.loads(raw) if raw else None
            return error.code, raw, parsed

    def location_query(self, project):
        return urllib.parse.urlencode({"location[directory]": str(project)})

    def data(self, response):
        if isinstance(response, dict) and "data" in response:
            return response["data"]
        return response

    def get_json(self, session, path, timeout=10):
        status, _raw, parsed = self.request(session, "GET", path, timeout=timeout)
        self.assertEqual(status, 200, "public read API request failed")
        return parsed

    def get_catalog(self, session, project, kind):
        response = self.get_json(session, "/api/" + kind + "?" + self.location_query(project))
        self.assertTrue(isinstance(response, dict), "public catalog response was not an object")
        self.assertEqual(response.get("location", {}).get("directory"), str(project))
        values = response.get("data")
        self.assertTrue(isinstance(values, list), "public catalog data was not a list")
        return values

    def create_session(self, session, project):
        status, _raw, response = self.request(
            session, "POST", "/api/session?" + self.location_query(project),
            body={"location": {"directory": str(project)}},
        )
        self.assertIn(status, (200, 201), "public Session creation failed")
        values = self.data(response)
        session_id = values.get("id") if isinstance(values, dict) else None
        self.assertTrue(isinstance(session_id, str) and session_id, "public Session ID was missing")
        return session_id

    def endpoint(self, operation, session_id, project):
        encoded = urllib.parse.quote(session_id, safe="")
        if operation == "command":
            return "/api/session/" + encoded + "/command?" + self.location_query(project)
        return "/api/experimental/session/" + encoded + "/skill?" + self.location_query(project)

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

    def snapshot(self, session, session_id, project):
        query = self.location_query(project)
        values = {}
        for name, path in (
            ("session", "/api/session/" + urllib.parse.quote(session_id, safe="") + "?" + query),
            ("messages", "/api/session/" + urllib.parse.quote(session_id, safe="")
             + "/message?order=asc&limit=100&" + query),
            ("inbox", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/inbox?" + query),
            ("active", "/api/session/active?" + query),
        ):
            values[name] = self.get_json(session, path)
        values["model_count"] = self.model_request_count()
        return values

    def model_request_count(self):
        with self.model.lock:
            return len(self.model.requests)

    def wait_model_request(self, previous, deadline):
        while time.monotonic() < deadline:
            with self.model.lock:
                count = len(self.model.requests)
                record = self.model.requests[-1] if count > previous else None
            if record is not None:
                self.assertEqual(count, previous + 1, "operation produced more than one model request")
                self.assertTrue(record["completed"].wait(max(0, deadline - time.monotonic())),
                                "synthetic model request did not complete before watchdog")
                return record["body"]
            time.sleep(0.02)
        self.fail("synthetic model request did not arrive before watchdog")

    def wait_idle(self, session, project, deadline):
        path = "/api/session/active?" + self.location_query(project)
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.request(session, "GET", path, timeout=min(10, remaining))
            self.assertEqual(status, 200, "public active-session read failed")
            active = self.data(response)
            if isinstance(active, dict) and active == {}:
                return
            time.sleep(min(0.03, max(0, deadline - time.monotonic())))
        self.fail("active Session did not become idle before watchdog")

    def assert_model_content(self, body, text):
        messages = body.get("messages")
        self.assertTrue(isinstance(messages, list), "model request messages was not an array")
        users = [message for message in messages
                 if isinstance(message, dict) and message.get("role") == "user"]
        self.assertEqual(len(users), 1, "fresh prompt did not have one user message")
        self.assertEqual(users[0].get("content"), text, "model received the wrong rendered user content")

    def history(self, session, session_id, project, deadline):
        self.wait_idle(session, project, deadline)
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "history read exceeded operation watchdog")
        path = ("/api/session/" + urllib.parse.quote(session_id, safe="")
                + "/message?order=asc&limit=100&" + self.location_query(project))
        status, _raw, response = self.request(session, "GET", path, timeout=min(10, remaining))
        self.assertEqual(status, 200, "public history request failed")
        values = self.data(response)
        self.assertTrue(isinstance(values, list), "public history data was not a list")
        return values

    def assert_command_completion(self, messages, expected_user):
        users = [message for message in messages if isinstance(message, dict) and message.get("type") == "user"]
        self.assertEqual(len(users), 1, "command winner did not save exactly one user message")
        self.assertEqual(users[0].get("text"), expected_user)
        finals = [message for message in messages if isinstance(message, dict)
                  and message.get("type") == "assistant" and message.get("finish") == "stop"
                  and any(isinstance(block, dict) and block.get("type") == "text"
                          and block.get("text") == PRIORITY_DONE for block in message.get("content", []))]
        self.assertEqual(len(finals), 1, "history did not end with PRIORITY_DONE")

    def invoke(self, session, project, session_id, case):
        status, raw, parsed = self.request(
            session, "POST", self.endpoint(case["operation"], session_id, project),
            body=case["payload"],
        )
        self.assertEqual(status, case["http"], "public operation status mismatch for " + case["case"])
        if case["http"] == 204:
            self.assertEqual(raw, b"", "204 operation returned a body for " + case["case"])
            return
        self.assertTrue(self.json_types_equal(case["body"], parsed),
                        "public error body mismatch for " + case["case"])

    def test_priority_fixture_and_effects(self):
        cases = self.load_cases()
        profile = self.profile("primary")
        external_config, _late_skill = self.write_primary_fixtures(profile)
        with self.serving(profile, external_config) as session:
            commands = self.get_catalog(session, profile["project"], "command")
            user_commands = [item for item in commands
                             if item.get("name") in {"collision", "failure-fixture", "after-command"}]
            self.assertEqual([item.get("name") for item in user_commands],
                             ["collision", "failure-fixture", "after-command"])
            self.assertEqual(user_commands[0].get("description"), "Late command")
            agents = self.get_catalog(session, profile["project"], "agent")
            self.assertFalse(any(item.get("id") == "missing-fixture-agent" for item in agents),
                             "missing fixture agent unexpectedly appeared in agent catalog")

            skills = self.get_catalog(session, profile["project"], "skill")
            self.assertEqual([item.get("id") for item in skills],
                             ["opencode", "report", "browser", "blocked-other", "collision-skill", "zz-end"])
            by_id = {item["id"]: item for item in skills}
            self.assertNotIn("blocked-skill", by_id)
            self.assertNotIn("legacy-hidden", by_id)
            self.assertEqual(by_id["collision-skill"].get("name"), "Late skill")
            self.assertEqual(by_id["collision-skill"].get("description"), "Late skill description")
            self.assertEqual(by_id["collision-skill"].get("path"), str(profile["late_dir"] / "collision-skill" / "SKILL.md"))
            self.assertEqual(by_id["collision-skill"].get("content"), "LATE_SKILL\n")

            session_id = self.create_session(session, profile["project"])
            initial = self.snapshot(session, session_id, profile["project"])
            self.assertEqual(self.data(initial["messages"]), [], "fresh Session history was not empty")
            self.assertEqual(self.data(initial["inbox"]), [], "fresh Session inbox was not empty")
            self.assertEqual(initial["model_count"], 0, "model was contacted before a successful operation")

            for case in cases[:6]:
                before = self.snapshot(session, session_id, profile["project"])
                self.invoke(session, profile["project"], session_id, case)
                after = self.snapshot(session, session_id, profile["project"])
                self.assertTrue(self.json_types_equal(before, after),
                                "rejected operation changed public Session state for " + case["case"])

            before_command = self.model_request_count()
            command_deadline = time.monotonic() + 35
            self.invoke(session, profile["project"], session_id, cases[6])
            model_body = self.wait_model_request(before_command, command_deadline)
            self.assert_model_content(model_body, "LATE_COMMAND")
            messages = self.history(session, session_id, profile["project"], command_deadline)
            self.assert_command_completion(messages, "LATE_COMMAND")

            skill_deadline = time.monotonic() + 35
            before_skill_count = self.model_request_count()
            self.invoke(session, profile["project"], session_id, cases[7])
            messages = self.history(session, session_id, profile["project"], skill_deadline)
            self.assertEqual(self.model_request_count(), before_skill_count,
                             "resume:false skill winner started a model request")
            skill_messages = [message for message in messages
                              if isinstance(message, dict) and message.get("type") == "skill"
                              and message.get("skill") == "collision-skill"]
            self.assertEqual(len(skill_messages), 1)
            self.assertEqual(skill_messages[0].get("name"), "Late skill")
            self.assertEqual(skill_messages[0].get("text"), "LATE_SKILL\n")

    def test_independent_names(self):
        profile = self.profile("independent")
        external_config, _late_skill = self.write_secondary_fixtures(profile)
        with self.serving(profile, external_config) as session:
            commands = self.get_catalog(session, profile["project"], "command")
            own_commands = [item for item in commands if item.get("name") == "independent-command"]
            self.assertEqual(len(own_commands), 1)
            self.assertEqual(own_commands[0].get("description"), "Independent late command")
            skills = self.get_catalog(session, profile["project"], "skill")
            own_skills = [item for item in skills if item.get("id") == "independent-skill"]
            self.assertEqual(len(own_skills), 1)
            self.assertEqual(own_skills[0].get("name"), "Independent late skill")
            self.assertEqual(own_skills[0].get("path"), str(profile["late_dir"] / "independent-skill" / "SKILL.md"))
            self.assertEqual(own_skills[0].get("content"), "INDEPENDENT_LATE_SKILL\n")

            session_id = self.create_session(session, profile["project"])
            command_deadline = time.monotonic() + 35
            before_command = self.model_request_count()
            self.invoke(session, profile["project"], session_id,
                        {"operation": "command", "case": "independent-command",
                         "payload": {"name": "independent-command", "text": ""}, "http": 204, "body": ""})
            model_body = self.wait_model_request(before_command, command_deadline)
            self.assert_model_content(model_body, "INDEPENDENT_LATE_COMMAND")
            self.assert_command_completion(self.history(session, session_id, profile["project"], command_deadline),
                                           "INDEPENDENT_LATE_COMMAND")

            skill_deadline = time.monotonic() + 35
            before_skill = self.model_request_count()
            self.invoke(session, profile["project"], session_id,
                        {"operation": "skill", "case": "independent-skill",
                         "payload": {"id": "independent-skill", "resume": False}, "http": 204, "body": ""})
            messages = self.history(session, session_id, profile["project"], skill_deadline)
            self.assertEqual(self.model_request_count(), before_skill,
                             "independent resume:false skill started a model request")
            own_skill_messages = [message for message in messages if isinstance(message, dict)
                                  and message.get("type") == "skill"
                                  and message.get("skill") == "independent-skill"]
            self.assertEqual(len(own_skill_messages), 1)
            self.assertEqual(own_skill_messages[0].get("name"), "Independent late skill")
            self.assertEqual(own_skill_messages[0].get("text"), "INDEPENDENT_LATE_SKILL\n")

            for operation, payload, expected in (
                ("command", {"name": "independent-missing", "text": "ignored"},
                 {"_tag": "CommandNotFoundError", "command": "independent-missing",
                  "message": "Command not found: independent-missing"}),
                ("skill", {"id": "independent-missing", "resume": False},
                 {"_tag": "SkillNotFoundError", "skill": "independent-missing",
                  "message": "Skill not found: independent-missing"}),
            ):
                case = {"operation": operation, "case": "independent-unknown", "payload": payload,
                        "http": 404, "body": expected}
                before = self.snapshot(session, session_id, profile["project"])
                self.invoke(session, profile["project"], session_id, case)
                after = self.snapshot(session, session_id, profile["project"])
                self.assertTrue(self.json_types_equal(before, after),
                                "independent unknown-name rejection changed Session state")


if __name__ == "__main__":
    unittest.main()
