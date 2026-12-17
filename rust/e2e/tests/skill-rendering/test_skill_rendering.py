"""Public rendering checks for command and skill user content."""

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


RENDER_CASES_SHA256 = "c8fc43289d13a3dc9c29e6b3a679f05440b3356c71ecd9365d14e7ff637a0611"
RENDER_DONE = "RENDER_DONE"
TEMPLATE_CASES = [
    ("Explain $ARGUMENTS.", "α \"β γ\" 🙂", "Explain α \"β γ\" 🙂."),
    ("Explain $ARGUMENTS.", "", "Explain ."),
    ("First $1. Rest $2.", "\"alpha beta\" gamma delta", "First alpha beta. Rest gamma delta."),
    ("<$1>|<$2>", "'alpha beta' gamma delta", "<alpha beta>|<gamma delta>"),
    ("<$1>|<$2>", "", "<>|<>"),
    ("$1/$3", "one two three four", "one/three four"),
    ("$1|$2|$1", "a b c", "a|b c|a"),
    ("Run awk '{print $0}' on $1.", "app.log", "Run awk '{print $0}' on app.log."),
    ("Explain.", "alpha beta", "Explain.\n\nalpha beta"),
    ("  Explain.\n", " \t ", "Explain."),
    ("First $1. Rest $2.", "\"$ARGUMENTS\" tail", "First $ARGUMENTS. Rest tail."),
    ("<$1>|<$2>", "a\u00a0b\ufeffc", "<a>|<b c>"),
    ("<$1>|<$2>", "a\u0085b c", "<a\u0085b>|<c>"),
    ("\ufeff  Keep e\u0301 🙂  \ufeff", "", "Keep e\u0301 🙂"),
    ("$1|$2", "[iMaGe 12] tail more", "[iMaGe 12]|tail more"),
    ("$1|$10", "1 2 3 4 5 6 7 8 9 10 11", "1|10 11"),
    ("<$1>|<$2>", "\"\" two three", "<>|<two three>"),
]
SPECIAL_VALUES = ("$&", "$$", "$`", "$'")
SKILL_BODY = '\n  Skill α\n\n$1 "$ARGUMENTS"\n  \n'
SKILL_FILE_CONTENT = '---\nname: Render α\n---\n\n  Skill α\n\n$1 "$ARGUMENTS"\n  \n'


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
            "id": "m5-render-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": RENDER_DONE},
                         "finish_reason": None}],
        }
        terminal = {
            "id": "m5-render-model",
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


class SkillRenderingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-skill-rendering-")
        self.area = Path(self.temp.name).resolve()
        self.process = None
        self.reader = None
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

    def data(self, response):
        return response.get("data", response) if isinstance(response, dict) else response

    def start_product(self):
        control = self.area / "control"
        self.root = self.area / "root"
        self.tmp = control / "tmp"
        self.home = control / "home"
        self.config_dir = control / "config-dir"
        self.instructions = control / "instructions"
        self.skill_dir = self.config_dir / "skills" / "render-alpha"
        self.commands_dir = self.config_dir / "commands"
        for path in (control, self.root, self.tmp, self.home, self.config_dir,
                     self.instructions, self.skill_dir, self.commands_dir):
            path.mkdir(parents=True, exist_ok=True)
        git_env = {key: value for key, value in os.environ.items()
                   if not key.startswith("GIT_CONFIG_") and key not in {
                       "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                       "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                   }}
        git_env.update({
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "Rendering Fixture",
            "GIT_AUTHOR_EMAIL": "rendering@example.invalid",
            "GIT_COMMITTER_NAME": "Rendering Fixture",
            "GIT_COMMITTER_EMAIL": "rendering@example.invalid",
        })
        initialized = subprocess.run(["git", "init", "-b", "fixture", str(self.root)], cwd=self.area,
                                     env=git_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        self.assertEqual(initialized.returncode, 0, "could not initialize private project repository")
        self.assertTrue((self.root / ".git").is_dir() and not (self.root / ".git").is_symlink(),
                        "private project was not an ordinary Git repository")
        committed = subprocess.run(
            ["git", "-c", "user.name=Rendering Fixture", "-c", "user.email=rendering@example.invalid",
             "-c", "core.hooksPath=" + os.devnull, "-C", str(self.root), "commit", "--allow-empty", "-m",
             "rendering fixture"],
            cwd=self.area, env=git_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        self.assertEqual(committed.returncode, 0, "could not create private empty Git commit")

        commands = {"commands": {}}
        self.command_cases = []
        index = 0
        for template, input_text, expected in TEMPLATE_CASES:
            self.add_command_case(commands, index, template, input_text, expected)
            index += 1
        for value in SPECIAL_VALUES:
            self.add_command_case(commands, index, "Explain $ARGUMENTS.", value, "Explain " + value + ".")
            index += 1
            self.add_command_case(commands, index, "Explain $1.", '"' + value + '"', "Explain " + value + ".")
            index += 1
        trim_template = "  Explain.\n"
        self.add_command_case(commands, index, trim_template, " one ", "Explain.\n\n\n one")
        self.assertEqual(len(self.command_cases), 52)

        config_path = control / "config.json"
        config_path.write_text(json.dumps(commands, ensure_ascii=False), encoding="utf-8")
        skill_bytes = SKILL_FILE_CONTENT.encode("utf-8")
        (self.skill_dir / "SKILL.md").write_bytes(skill_bytes)
        self.assertEqual((self.skill_dir / "SKILL.md").read_bytes(), skill_bytes,
                         "skill fixture bytes did not match the exact UTF-8 input")

        self.token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        self.binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        command = [
            str(self.binary), "serve", "--port", "0", "--db", str(control / "session.sqlite"),
            "--directory", str(self.root), "--base-url",
            "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "none",
            "--max-steps", "2", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(self.instructions),
        ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(control / "xdg-config"),
            "XDG_DATA_HOME": str(control / "xdg-data"),
            "XDG_CACHE_HOME": str(control / "xdg-cache"),
            "XDG_STATE_HOME": str(control / "xdg-state"),
            "TMPDIR": str(self.tmp),
            "OPENCODE_CONFIG": str(config_path),
            "OPENCODE_CONFIG_DIR": str(self.config_dir),
            "OPENCODE_RUST_HTTP_TOKEN": self.token,
        }
        self.process = subprocess.Popen(command, cwd=self.root, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        text=True, bufsize=1)
        self.stdout = queue.Queue()
        self.reader = threading.Thread(target=self.read_output, daemon=True)
        self.reader.start()
        ready = None
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            event = self.next_output(max(0.01, deadline - time.monotonic()))
            if event.get("event") == "ready":
                ready = event
                break
        self.assertTrue(isinstance(ready, dict) and ready.get("event") == "ready",
                        "serve did not emit ready")
        self.assertTrue(isinstance(ready.get("url"), str), "serve ready URL is missing")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertEqual(parsed.scheme, "http", "serve ready URL did not use HTTP")
        self.assertEqual(parsed.hostname, "127.0.0.1", "serve ready URL was not loopback")
        self.http_base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.basic = "Basic " + base64.b64encode(("opencode:" + self.token).encode()).decode()

    def add_command_case(self, config, index, template, input_text, json_expected):
        json_name = "render-json-%02d" % index
        markdown_name = "render-markdown-%02d" % index
        config["commands"][json_name] = {"template": template}
        self.commands_dir.joinpath(markdown_name + ".md").write_text(
            "---\ndescription: Public rendering fixture\n---\n" + template,
            encoding="utf-8",
        )
        if index == 25:
            markdown_expected = "Explain.\n\n one"
        else:
            markdown_expected = json_expected
        self.command_cases.extend([
            {"source": "json", "name": json_name, "input": input_text, "expected": json_expected},
            {"source": "markdown", "name": markdown_name, "input": input_text,
             "expected": markdown_expected},
        ])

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

    def api_request(self, method, path, body=None, timeout=10):
        headers = {"Authorization": self.basic}
        payload = None if body is None else json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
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
        return urllib.parse.urlencode({"location[directory]": str(self.root)})

    def get_json(self, path, timeout=10):
        status, _raw, parsed = self.api_request("GET", path, timeout=timeout)
        self.assertEqual(status, 200, "public read API request failed")
        return parsed

    def create_session(self, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "positive scenario expired before Session creation")
        status, _raw, response = self.api_request(
            "POST", "/api/session?" + self.location_query(),
            {"location": {"directory": str(self.root)}}, timeout=min(10, remaining),
        )
        self.assertIn(status, (200, 201), "public Session creation failed")
        values = self.data(response)
        session_id = values.get("id") if isinstance(values, dict) else None
        self.assertTrue(isinstance(session_id, str) and session_id, "public Session ID is missing")
        return session_id

    def model_request_count(self):
        with self.model.lock:
            return len(self.model.requests)

    def wait_model_request(self, previous, deadline):
        while time.monotonic() < deadline:
            with self.model.lock:
                count = len(self.model.requests)
                request = self.model.requests[-1] if count > previous else None
            if request is not None:
                self.assertEqual(count, previous + 1, "one operation produced multiple model requests")
                self.assertTrue(request["completed"].wait(max(0, deadline - time.monotonic())),
                                "synthetic model request did not complete before deadline")
                return request["body"]
            time.sleep(0.02)
        self.fail("synthetic model request did not arrive before the scenario deadline")

    def wait_idle(self, deadline):
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.api_request(
                "GET", "/api/session/active?" + self.location_query(), timeout=min(10, remaining),
            )
            self.assertEqual(status, 200, "public active-session read failed")
            active = self.data(response)
            if isinstance(active, dict) and active == {}:
                return
            time.sleep(min(0.03, max(0, deadline - time.monotonic())))
        self.fail("active Session did not become idle before the 35-second watchdog")

    def assert_model_user(self, model_body, expected):
        messages = model_body.get("messages")
        self.assertTrue(isinstance(messages, list), "synthetic model request has no messages array")
        user_messages = [message for message in messages
                         if isinstance(message, dict) and message.get("role") == "user"]
        self.assertEqual(len(user_messages), 1, "fresh operation did not send one user message")
        self.assertEqual(user_messages[0].get("content"), expected,
                         "model user content differed from the complete expected rendering")

    def assert_history(self, session_id, expected, deadline):
        self.wait_idle(deadline)
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "history read exceeded the positive scenario watchdog")
        status, _raw, response = self.api_request(
            "GET", "/api/session/" + urllib.parse.quote(session_id, safe="")
            + "/message?order=asc&limit=100&" + self.location_query(),
            timeout=min(10, remaining),
        )
        self.assertEqual(status, 200, "public V2 history request failed")
        messages = self.data(response)
        self.assertTrue(isinstance(messages, list), "public history data is not a list")
        users = [message for message in messages if isinstance(message, dict) and message.get("type") == "user"]
        self.assertEqual(len(users), 1, "history did not contain exactly one user message")
        self.assertEqual(users[0].get("text"), expected, "history user text differed from expected rendering")
        finals = [message for message in messages if isinstance(message, dict)
                  and message.get("type") == "assistant" and message.get("finish") == "stop"
                  and any(isinstance(block, dict) and block.get("type") == "text"
                          and block.get("text") == RENDER_DONE for block in message.get("content", []))]
        self.assertEqual(len(finals), 1, "history did not contain one final RENDER_DONE assistant")

    def invoke_command(self, session_id, name, input_text, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "positive scenario expired before command invocation")
        status, raw, _response = self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(session_id, safe="")
            + "/command?" + self.location_query(),
            {"name": name, "text": input_text}, timeout=min(10, remaining),
        )
        self.assertEqual(status, 204, "command invocation did not return HTTP 204")
        self.assertEqual(raw, b"", "204 command invocation returned a body")

    def run_command_case(self, case):
        deadline = time.monotonic() + 35
        session_id = self.create_session(deadline)
        previous = self.model_request_count()
        self.invoke_command(session_id, case["name"], case["input"], deadline)
        model_body = self.wait_model_request(previous, deadline)
        self.assert_model_user(model_body, case["expected"])
        self.assert_history(session_id, case["expected"], deadline)

    def load_render_cases(self):
        path = self.required_path("OPENCODE_TEST_RENDER_CASES")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), RENDER_CASES_SHA256,
                         "public init/review fixture SHA-256 mismatch")
        values = json.loads(raw)
        self.assertTrue(isinstance(values, dict) and isinstance(values.get("cases"), list)
                        and len(values["cases"]) == 2, "public init/review fixture shape mismatch")
        indexed = {item.get("command"): item for item in values["cases"] if isinstance(item, dict)}
        self.assertEqual(set(indexed), {"init", "review"}, "fixture command set mismatch")
        return indexed

    def run_named_command(self, name, input_text, expected):
        case = {"name": name, "input": input_text, "expected": expected}
        self.run_command_case(case)

    def run_skill(self, skill_id):
        deadline = time.monotonic() + 35
        session_id = self.create_session(deadline)
        location = self.data(self.get_json("/api/location?" + self.location_query()))
        self.assertEqual(location.get("directory"), str(self.root), "skill invocation location did not match ROOT")
        project = location.get("project")
        self.assertTrue(isinstance(project, dict), "skill invocation location project was not an object")
        self.assertEqual(project.get("directory"), str(self.root),
                         "skill invocation project directory did not match ROOT")
        previous = self.model_request_count()
        remaining = deadline - time.monotonic()
        status, raw, _response = self.api_request(
            "POST", "/api/experimental/session/" + urllib.parse.quote(session_id, safe="")
            + "/skill?" + self.location_query(), {"id": skill_id, "resume": None},
            timeout=min(10, remaining),
        )
        self.assertEqual(status, 204, "skill invocation did not return HTTP 204")
        self.assertEqual(raw, b"", "204 skill invocation returned a body")
        model_body = self.wait_model_request(previous, deadline)
        self.assert_model_user(model_body, SKILL_BODY)
        self.wait_idle(deadline)
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "skill history read exceeded the watchdog")
        status, _raw, response = self.api_request(
            "GET", "/api/session/" + urllib.parse.quote(session_id, safe="")
            + "/message?order=asc&limit=100&" + self.location_query(), timeout=min(10, remaining),
        )
        self.assertEqual(status, 200, "public skill history request failed")
        messages = self.data(response)
        self.assertTrue(isinstance(messages, list), "public skill history data is not a list")
        selected = [message for message in messages if isinstance(message, dict)
                    and message.get("type") == "skill" and message.get("skill") == skill_id]
        self.assertEqual(len(selected), 1, "history did not contain exactly one selected skill message")
        self.assertEqual(selected[0].get("name"), "Render α")
        self.assertEqual(selected[0].get("text"), SKILL_BODY, "history skill body was altered")
        finals = [message for message in messages if isinstance(message, dict)
                  and message.get("type") == "assistant" and message.get("finish") == "stop"
                  and any(isinstance(block, dict) and block.get("type") == "text"
                          and block.get("text") == RENDER_DONE for block in message.get("content", []))]
        self.assertEqual(len(finals), 1, "skill history did not finish with RENDER_DONE")

    def capture_bridge_profiles(self):
        profiles = [path for path in self.tmp.iterdir() if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(profiles, "no bridge profile existed before Native close")
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in profiles),
                        "captured bridge profile was not an ordinary directory")
        return profiles

    def wait_profiles_removed(self, profiles, deadline):
        while time.monotonic() < deadline:
            current = [path for path in self.tmp.iterdir() if path.name.startswith("opencode-rust-bridge-")]
            if not current and all(not profile.exists() for profile in profiles):
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profile remained after Native close")

    def close_product(self):
        profiles = self.capture_bridge_profiles()
        request = urllib.request.Request(
            self.http_base + "/experimental/m2/command",
            data=json.dumps({"id": "close", "op": "close"}).encode(),
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"}, method="POST",
        )
        started = time.monotonic()
        with urllib.request.urlopen(request, timeout=10) as response:
            body = response.read()
            self.assertEqual(response.status, 200, "Native close status mismatch")
        self.assertEqual(json.loads(body), {"id": "close", "ok": True, "result": None})
        deadline = started + 10
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "Native close deadline expired before product exit")
        self.assertEqual(self.process.wait(timeout=remaining), 0, "product exit status mismatch")
        self.reader.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.reader.is_alive(), "product output reader did not reach EOF")
        self.wait_profiles_removed(profiles, deadline)
        self.assertLessEqual(time.monotonic() - started, 10, "Native close exceeded ten seconds")

    def test_command_rendering_and_exact_history(self):
        builtins = self.load_render_cases()
        self.start_product()
        location = self.data(self.get_json("/api/location?" + self.location_query()))
        self.assertEqual(location.get("directory"), str(self.root), "location directory did not match ROOT")
        project = location.get("project")
        self.assertTrue(isinstance(project, dict), "location project was not an object")
        self.assertEqual(project.get("directory"), str(self.root), "project directory did not match ROOT")

        discovered = self.data(self.get_json("/api/command?" + self.location_query()))
        self.assertTrue(isinstance(discovered, list), "command discovery did not return a list")
        discovered_names = {item.get("name") for item in discovered if isinstance(item, dict)}
        for case in self.command_cases:
            self.assertIn(case["name"], discovered_names, "configured command was not discovered")
        for item in ("init", "review"):
            self.assertIn(item, discovered_names, "built-in command was not discovered")

        for case in self.command_cases:
            with self.subTest(source=case["source"], command=case["name"]):
                self.run_command_case(case)

        for name in ("init", "review"):
            fixture = builtins[name]
            expected = fixture["expected"].replace("$ROOT", str(self.root))
            self.run_named_command(name, fixture["input"], expected)

        skills = self.data(self.get_json("/api/skill?" + self.location_query()))
        self.assertTrue(isinstance(skills, list), "skill discovery did not return a list")
        matches = [item for item in skills if isinstance(item, dict) and item.get("name") == "Render α"]
        self.assertEqual(len(matches), 1, "Render α was not discovered exactly once")
        skill_id = matches[0].get("id")
        self.assertTrue(isinstance(skill_id, str) and skill_id, "discovered skill ID was missing")
        self.run_skill(skill_id)
        self.close_product()


if __name__ == "__main__":
    unittest.main()
