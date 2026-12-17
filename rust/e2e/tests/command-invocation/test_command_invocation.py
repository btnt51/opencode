"""Public native command invocation and refusal checks."""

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

import test_skill_rendering


CASES_SHA256 = "434002789df63321b4fef2e9577ae3a15151df46861f3ec161b19fc6b7c8da4d"


class InvocationModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        self.marker_path = None
        self.input_path = None
        super().__init__(("127.0.0.1", 0), InvocationModelHandler)


class InvocationModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        record = {
            "path": urllib.parse.urlsplit(self.path).path,
            "body": body,
            "marker_bytes": (self.server.marker_path.read_bytes()
                             if self.server.marker_path.is_file() else None),
            "input_bytes": self.server.input_path.read_bytes(),
            "completed": threading.Event(),
        }
        with self.server.lock:
            self.server.requests.append(record)
        model = body.get("model", "fixture-model")
        chunks = [
            {"id": "m5-invocation-model", "object": "chat.completion.chunk", "created": 1,
             "model": model, "choices": [{"index": 0,
                                           "delta": {"role": "assistant", "content": "INVOKE_DONE"},
                                           "finish_reason": None}]},
            {"id": "m5-invocation-model", "object": "chat.completion.chunk", "created": 1,
             "model": model, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ]
        payload = b"".join(b"data: " + json.dumps(chunk).encode() + b"\n\n" for chunk in chunks) \
            + b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        record["completed"].set()


class CommandInvocationTests(unittest.TestCase):
    required_path = test_skill_rendering.SkillRenderingTests.required_path
    location_query = test_skill_rendering.SkillRenderingTests.location_query
    data = test_skill_rendering.SkillRenderingTests.data
    get_json = test_skill_rendering.SkillRenderingTests.get_json
    capture_bridge_profiles = test_skill_rendering.SkillRenderingTests.capture_bridge_profiles
    wait_profiles_removed = test_skill_rendering.SkillRenderingTests.wait_profiles_removed
    close_product = test_skill_rendering.SkillRenderingTests.close_product

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-command-invocation-")
        self.area = Path(self.temp.name).resolve()
        self.process = None
        self.reader = None
        self.stdout = None
        self.model = InvocationModelServer()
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

    def required_invocation_cases(self):
        value = os.environ.get("OPENCODE_TEST_INVOCATION_CASES")
        self.assertTrue(value and Path(value).is_absolute(),
                        "absolute OPENCODE_TEST_INVOCATION_CASES is required")
        path = Path(value)
        self.assertTrue(path.is_file(), "public invocation cases file is missing")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), CASES_SHA256,
                         "public invocation cases SHA-256 mismatch")
        self.cases_path = path
        cases = json.loads(raw)
        self.assertIsInstance(cases.get("commands"), dict)
        self.assertEqual(cases.get("payload"), {"name": "fixture-invoke", "text": ""})
        return cases

    def api_request(self, method, path, body=None, timeout=10):
        headers = {"Authorization": self.basic}
        payload = None if body is None else json.dumps(
            body, ensure_ascii=False, separators=(",", ":")).encode()
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.http_base + path, data=payload,
                                         headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.status
                raw = response.read()
        except urllib.error.HTTPError as error:
            status = error.code
            raw = error.read()
            error.close()
        try:
            parsed = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = raw.decode("utf-8", "replace") if raw else None
        return status, raw, parsed

    def git_env(self):
        env = {key: value for key, value in os.environ.items()
               if not key.startswith("GIT_CONFIG_") and key not in {
                   "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                   "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
               }}
        env.update({
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "Invocation Fixture",
            "GIT_AUTHOR_EMAIL": "invocation@example.invalid",
            "GIT_COMMITTER_NAME": "Invocation Fixture",
            "GIT_COMMITTER_EMAIL": "invocation@example.invalid",
        })
        return env

    def initialize_git_root(self, root):
        git_env = self.git_env()
        initialized = subprocess.run(["git", "init", "-b", "fixture", str(root)], cwd=self.area,
                                     env=git_env, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, check=False)
        self.assertEqual(initialized.returncode, 0, "could not initialize private Git ROOT")
        self.assertTrue((root / ".git").is_dir() and not (root / ".git").is_symlink(),
                        "ROOT was not an ordinary Git repository")
        committed = subprocess.run(
            ["git", "-c", "user.name=Invocation Fixture", "-c", "user.email=invocation@example.invalid",
             "-c", "core.hooksPath=" + os.devnull, "-C", str(root), "commit", "--allow-empty", "-m",
             "invocation fixture"],
            cwd=self.area, env=git_env, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, check=False,
        )
        self.assertEqual(committed.returncode, 0, "could not initialize private Git commit")

    def start_product(self, cases, permission, config_commands=None, project_commands=None,
                      project_policies=None):
        control = self.area / "control"
        self.root = self.area / "root"
        self.tmp = control / "tmp"
        self.home = control / "home"
        self.xdg = {name: control / name for name in ("xdg-config", "xdg-data", "xdg-cache", "xdg-state")}
        self.instructions = control / "instructions"
        for path in (control, self.root, self.tmp, self.home, *self.xdg.values(), self.instructions):
            path.mkdir(parents=True, exist_ok=True)
        self.initialize_git_root(self.root)
        self.project_config = self.root / "opencode.json"
        self.project_config.write_text("{}", encoding="utf-8")
        self.input_path = self.root / "invocation-input.txt"
        self.input_path.write_bytes(cases["input"]["invocation-input.txt"].encode())
        self.marker_path = self.root / "invocation-marker.txt"
        self.attack_marker_path = self.root / "invocation-attack-marker.txt"
        self.assertFalse(self.marker_path.exists(), "invocation marker existed before the profile")
        self.assertFalse(self.attack_marker_path.exists(), "attack marker existed before the profile")

        if config_commands is None:
            config_commands = cases["commands"]
        if project_commands is not None or project_policies is not None:
            self.project_config.write_text(json.dumps({
                "commands": project_commands or {},
                "policies": project_policies or [],
            }), encoding="utf-8")
        self.config_path = control / "config.json"
        self.config_path.write_text(json.dumps({"commands": config_commands}), encoding="utf-8")
        self.permission_path = control / "permission.json"
        self.permission_path.write_text(json.dumps(permission), encoding="utf-8")
        self.input_snapshots = {
            self.config_path: self.config_path.read_bytes(),
            self.permission_path: self.permission_path.read_bytes(),
            self.project_config: self.project_config.read_bytes(),
            self.input_path: self.input_path.read_bytes(),
        }
        self.root_snapshot = self.snapshot_root(self.root)
        self.model.marker_path = self.marker_path
        self.model.input_path = self.input_path

        self.token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        command = [
            str(binary), "serve", "--port", "0", "--db", str(control / "session.sqlite"),
            "--directory", str(self.root), "--base-url",
            "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
            "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "read",
            "--max-steps", "4", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(self.instructions), "--permission-config", str(self.permission_path),
        ]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.xdg["xdg-config"]),
            "XDG_DATA_HOME": str(self.xdg["xdg-data"]),
            "XDG_CACHE_HOME": str(self.xdg["xdg-cache"]),
            "XDG_STATE_HOME": str(self.xdg["xdg-state"]),
            "TMPDIR": str(self.tmp),
            "OPENCODE_CONFIG": str(self.config_path),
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
        self.assertEqual(parsed.scheme, "http")
        self.assertEqual(parsed.hostname, "127.0.0.1")
        self.http_base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.basic = "Basic " + base64.b64encode(("opencode:" + self.token).encode()).decode()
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
        except queue.Empty:
            self.fail("product event did not arrive before the operation deadline")
        if item is None:
            self.fail("product output reached EOF before expected event")
        return item

    def snapshot_root(self, root):
        snapshot = {}
        for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                snapshot[relative] = ("symlink", os.readlink(path))
            elif path.is_dir():
                snapshot[relative] = ("directory",)
            elif path.is_file():
                snapshot[relative] = ("file", path.read_bytes())
            else:
                snapshot[relative] = ("other",)
        return snapshot

    def command_catalog(self, command_name, deadline):
        path = "/api/command?" + self.location_query()
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.api_request("GET", path, timeout=min(10, remaining))
            self.assertEqual(status, 200, "public command catalog request failed")
            values = self.data(response)
            self.assertIsInstance(values, list, "public command catalog was not a list")
            matches = [item for item in values if isinstance(item, dict)
                       and item.get("name") == command_name]
            if matches:
                return matches[0]
            time.sleep(0.03)
        self.fail("fixture command was not discovered before the deadline")

    def create_session(self, session_id, title, deadline=None):
        timeout = 10 if deadline is None else min(10, deadline - time.monotonic())
        self.assertGreater(timeout, 0, "watchdog expired before Session creation")
        status, _raw, response = self.api_request(
            "POST", "/api/session?" + self.location_query(),
            {"id": session_id, "title": title, "location": {"directory": str(self.root)}}, timeout=timeout,
        )
        self.assertEqual(status, 200, "public Session creation failed")
        values = self.data(response)
        self.assertTrue(isinstance(values, dict) and values.get("id") == session_id,
                        "public Session ID did not match request")

    def invoke_command(self, session_id, payload, timeout=10):
        return self.api_request(
            "POST", "/api/session/" + urllib.parse.quote(session_id, safe="")
            + "/command?" + self.location_query(), payload, timeout=timeout)

    def side_effect_snapshot(self, session_id):
        messages = self.get_json("/api/session/" + urllib.parse.quote(session_id, safe="")
                                 + "/message?order=asc&limit=100&" + self.location_query())
        inbox = self.get_json("/api/session/" + urllib.parse.quote(session_id, safe="")
                              + "/inbox?" + self.location_query())
        active = self.get_json("/api/session/active?" + self.location_query())
        with self.model.lock:
            model_count = len(self.model.requests)
        return [self.data(messages), self.data(inbox), self.data(active), model_count]

    def wait_model_request(self, previous, deadline):
        while time.monotonic() < deadline:
            with self.model.lock:
                count = len(self.model.requests)
                request = self.model.requests[-1] if count > previous else None
            if request is not None:
                self.assertEqual(count, previous + 1, "one command produced multiple model requests")
                self.assertTrue(request["completed"].wait(max(0, deadline - time.monotonic())),
                                "model response did not complete before the watchdog")
                return request
            time.sleep(0.02)
        self.fail("model request did not arrive before the watchdog")

    def assert_terminal_history(self, session_id, expected_user, expected_answer, deadline):
        active = None
        while time.monotonic() < deadline:
            active = self.data(self.get_json("/api/session/active?" + self.location_query(),
                                             timeout=min(10, deadline - time.monotonic())))
            if active == {}:
                break
            time.sleep(0.03)
        self.assertEqual(active, {}, "Session did not become idle before the watchdog")
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "history read exceeded the watchdog")
        history = self.data(self.get_json(
            "/api/session/" + urllib.parse.quote(session_id, safe="")
            + "/message?order=asc&limit=100&" + self.location_query(),
            timeout=min(10, remaining)))
        self.assertIsInstance(history, list, "V2 message history was not a list")
        user_indices = [index for index, message in enumerate(history)
                        if isinstance(message, dict) and message.get("type") == "user"
                        and message.get("text") == expected_user]
        assistant_indices = [index for index, message in enumerate(history)
                             if isinstance(message, dict) and message.get("type") == "assistant"
                             and message.get("finish") == "stop"
                             and any(isinstance(block, dict) and block.get("type") == "text"
                                     and block.get("text") == expected_answer
                                     for block in message.get("content", []))]
        idle_indices = [index for index, message in enumerate(history)
                        if isinstance(message, dict) and message.get("type") == "idle"
                        and message.get("outcome") == self.cases["outcome"]]
        self.assertEqual(len(user_indices), 1, "V2 history omitted the exact user text")
        self.assertEqual(len(assistant_indices), 1, "V2 history omitted the exact assistant answer")
        self.assertTrue(any(user_indices[0] < assistant_indices[0] < idle_index
                            for idle_index in idle_indices),
                        "V2 history did not finish in terminal success order")

    def assert_snapshots(self, expected_root):
        self.assertEqual(self.snapshot_root(self.root), expected_root,
                         "ROOT snapshot changed outside the allowed marker")
        for path, snapshot in self.input_snapshots.items():
            self.assertTrue(path.is_file() and path.read_bytes() == snapshot,
                            "invocation input changed")
        self.assertTrue(self.instructions.is_dir() and not list(self.instructions.iterdir()),
                        "instruction directory changed")

    def model_request_count(self):
        with self.model.lock:
            return len(self.model.requests)

    def assert_refusal_without_side_effects(self, session_id, payload):
        catalog = self.command_catalog(payload["name"], time.monotonic() + 10)
        self.assertEqual(catalog.get("name"), payload["name"])
        before = self.side_effect_snapshot(session_id)
        status, raw, response = self.invoke_command(session_id, payload)
        self.assertGreaterEqual(status, 400)
        self.assertLess(status, 500)
        self.assertTrue(self.has_nonempty_error_message(response),
                        "rejected command omitted its safe error message")
        input_bytes = payload["text"].encode()
        if input_bytes:
            self.assertFalse(input_bytes in raw,
                             "rejected command response echoed the unsafe input")
        after = self.side_effect_snapshot(session_id)
        self.assertEqual(after, before, "rejected command changed Session side effects")
        self.assertFalse(self.marker_path.exists(), "rejected command created the invocation marker")
        self.assertFalse(self.attack_marker_path.exists(), "rejected command created the attack marker")

    def has_nonempty_error_message(self, value):
        if isinstance(value, str):
            return bool(value.strip())
        if isinstance(value, dict):
            if any(key in ("message", "error") and isinstance(item, str) and item.strip()
                   for key, item in value.items()):
                return True
            return any(self.has_nonempty_error_message(item) for item in value.values()
                       if isinstance(item, (dict, list)))
        if isinstance(value, list):
            return any(self.has_nonempty_error_message(item) for item in value)
        return False

    def finish_product(self):
        self.close_product()

    def test_allowed_invocation_creates_only_expected_marker_and_history(self):
        cases = self.required_invocation_cases()
        self.start_product(cases, {"projectID": "p", "agentRules": [{
            "action": "shell", "resource": "*", "effect": "allow",
        }]})
        self.assertEqual(self.project_config.read_bytes(), b"{}",
                         "project opencode.json did not start as empty JSON")
        deadline = time.monotonic() + 35
        catalog = self.command_catalog("fixture-invoke", deadline)
        self.assertEqual(catalog.get("description"), cases["catalog"][0]["description"])

        session_id = "invocation-allowed-session"
        item_title = "Invocation"
        self.create_session(session_id, item_title, deadline)
        previous = self.model_request_count()
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "positive watchdog expired before command invocation")
        status, raw, _response = self.invoke_command(session_id, cases["payload"], min(10, remaining))
        self.assertEqual(status, cases["http"])
        self.assertEqual(raw, b"")
        marker_bytes = cases["created"]["invocation-marker.txt"].encode()
        input_bytes = cases["input"]["invocation-input.txt"].encode()
        self.assertTrue(self.marker_path.is_file(), "allowed invocation did not create its marker")
        self.assertEqual(self.marker_path.read_bytes(), marker_bytes)
        self.assertEqual(self.input_path.read_bytes(), input_bytes)

        model_request = self.wait_model_request(previous, deadline)
        user_messages = [message for message in model_request["body"].get("messages", [])
                         if isinstance(message, dict) and message.get("role") == "user"]
        self.assertEqual(len(user_messages), 1)
        self.assertEqual(user_messages[0].get("content"), cases["user"])
        self.assertEqual(model_request.get("marker_bytes"), marker_bytes,
                         "command marker did not exist before the model request")
        self.assertEqual(model_request.get("path"), "/v1/chat/completions",
                         "model request used an unexpected HTTP endpoint")
        self.assertEqual(model_request.get("input_bytes"), input_bytes,
                         "input file changed before the model request")
        self.assertEqual(self.model_request_count(), previous + 1)
        self.assert_terminal_history(session_id, cases["user"], cases["answer"], deadline)

        self.finish_product()
        self.assertTrue(self.marker_path.is_file(), "marker disappeared during normal close")
        self.assertEqual(self.marker_path.read_bytes(), marker_bytes,
                         "marker content changed during normal close")
        expected_root = dict(self.root_snapshot)
        expected_root["invocation-marker.txt"] = ("file", marker_bytes)
        self.assert_snapshots(expected_root)

    def run_denied_profile(self, permission, config_commands=None, project_commands=None,
                           project_policies=None, payload=None):
        cases = self.required_invocation_cases()
        self.start_product(cases, permission, config_commands, project_commands, project_policies)
        session_id = "invocation-denied-session"
        self.create_session(session_id, "Invocation")
        self.assert_refusal_without_side_effects(session_id, payload or cases["payload"])
        self.finish_product()
        self.assertEqual(self.model_request_count(), 0,
                         "negative profile made a late model request after close")
        self.assert_snapshots(self.root_snapshot)

    def test_invocation_without_shell_allow_is_rejected(self):
        self.run_denied_profile({"projectID": "p", "agentRules": []})

    def test_invocation_with_explicit_shell_deny_is_rejected(self):
        self.run_denied_profile({"projectID": "p", "agentRules": [{
            "action": "shell", "resource": "*", "effect": "deny",
        }]})

    def test_project_command_and_self_assigned_policy_are_not_authority(self):
        cases = self.required_invocation_cases()
        self.run_denied_profile(
            {"projectID": "p", "agentRules": [{
                "action": "shell", "resource": "*", "effect": "allow",
            }]},
            config_commands={},
            project_commands=cases["commands"],
            project_policies=[{"action": "shell", "resource": "*", "effect": "allow"}],
        )

    def test_shell_syntax_in_user_input_is_not_executed(self):
        cases = self.required_invocation_cases()
        self.start_product(cases, {"projectID": "p", "agentRules": [{
            "action": "shell", "resource": "*", "effect": "allow",
        }]}, config_commands={"fixture-invoke": {
            "description": cases["commands"]["fixture-invoke"]["description"],
            "template": "$ARGUMENTS",
        }})
        payload = {
            "name": "fixture-invoke",
            "text": "!`printf 'INJECTED\\n' > invocation-attack-marker.txt`",
        }
        session_id = "invocation-input-session"
        self.create_session(session_id, "Invocation")
        self.assert_refusal_without_side_effects(session_id, payload)
        self.finish_product()
        self.assert_snapshots(self.root_snapshot)
