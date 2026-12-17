"""Public goal instruction rendering and compaction checks."""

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


CASES_SHA256 = "821d0ec27837eda13931e8a7c2ab4af4753a34e9ed53b7a92e38dd5143cc8b9e"
ACCOUNTING_PLUGIN_SHA256 = "ceaa1d506623b4faca5575294d706643205bb0d7353506987b03987509b5ad33"
ACCOUNTING_PLUGIN = Path("rust/e2e/tests/m3-compaction-accounting/accounting-effect.ts")


class ModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        self.responses = []
        self.hold_first = False
        self.release_first = threading.Event()
        super().__init__(("127.0.0.1", 0), ModelHandler)

    def configure(self, responses, hold_first):
        with self.lock:
            self.requests.clear()
            self.responses = list(responses)
            self.hold_first = hold_first
            self.release_first.clear()


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        with self.server.lock:
            index = len(self.server.requests)
            text = self.server.responses[index] if index < len(self.server.responses) else "UNEXPECTED_REQUEST"
            record = {"body": body, "response": text, "completed": threading.Event()}
            self.server.requests.append(record)
            should_hold = index == 0 and self.server.hold_first
        if should_hold:
            self.server.release_first.wait(timeout=45)
        model = body.get("model", "goal-model")
        chunks = [
            {"id": "m5-goal-instructions", "object": "chat.completion.chunk", "created": 1,
             "model": model,
             "choices": [{"index": 0, "delta": {"role": "assistant", "content": text},
                          "finish_reason": None}]},
            {"id": "m5-goal-instructions", "object": "chat.completion.chunk", "created": 1,
             "model": model, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ]
        payload = b"".join(b"data: " + json.dumps(chunk, ensure_ascii=False).encode("utf-8") + b"\n\n"
                           for chunk in chunks)
        payload += b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()
        record["completed"].set()


class GoalInstructionsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-goal-instructions-")
        self.area = Path(self.temp.name).resolve()
        self.server = None
        self.reader = None
        self.stdout = None
        self.model = ModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()

    def tearDown(self):
        self.model.release_first.set()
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

    def make_profile(self, label):
        root = (self.area / label / "ROOT").resolve()
        control = self.area / label / "control"
        home, tmp = control / "home", control / "tmp"
        xdg_config, xdg_data = control / "xdg-config", control / "xdg-data"
        xdg_cache, xdg_state = control / "xdg-cache", control / "xdg-state"
        empty = control / "empty-instructions"
        for path in (root, home, tmp, xdg_config, xdg_data, xdg_cache, xdg_state, empty):
            path.mkdir(parents=True, exist_ok=True)
        config = {"compaction": {"auto": False, "background": False, "keep": {"tokens": 0}}}
        (root / "opencode.json").write_text(json.dumps(config), encoding="utf-8")
        self.assertEqual(list(empty.iterdir()), [], "instruction-config was not empty")
        return {"root": root, "control": control, "home": home, "tmp": tmp,
                "xdg_config": xdg_config, "xdg_data": xdg_data,
                "xdg_cache": xdg_cache, "xdg_state": xdg_state, "empty": empty}

    def install_accounting_plugin(self, profile, case):
        plugin_root = self.required_path("OPENCODE_TEST_PLUGIN_ROOT")
        effect_root = self.required_path("OPENCODE_TEST_EFFECT_ROOT")
        self.assertTrue(plugin_root.is_dir(), "provided plugin root is not a directory")
        self.assertTrue(effect_root.is_dir(), "provided effect root is not a directory")
        source = (Path(__file__).resolve().parents[1] / "m3-compaction-accounting" / "accounting-effect.ts")
        raw = source.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), ACCOUNTING_PLUGIN_SHA256,
                         "public accounting plugin SHA-256 mismatch")
        plugin_file = profile["root"] / "accounting-effect.ts"
        plugin_file.write_bytes(raw)
        self.assertEqual(plugin_file.read_bytes(), raw, "accounting plugin copy differs from public fixture")

        node_modules = profile["root"] / "node_modules"
        scoped = node_modules / "@opencode"
        scoped.mkdir(parents=True)
        (scoped / "plugin").symlink_to(plugin_root, target_is_directory=True)
        (node_modules / "effect").symlink_to(effect_root, target_is_directory=True)

        observations = profile["control"] / "observations.jsonl"
        config = {"observations": str(observations), "supply": True,
                  "result": {"summary": case["summary"]}}
        (profile["root"] / ".accounting-config.json").write_text(json.dumps(config), encoding="utf-8")
        return plugin_file

    def start_product(self, profile, case, effect=False):
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        self.token = token
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(profile["home"]),
            "XDG_CONFIG_HOME": str(profile["xdg_config"]),
            "XDG_DATA_HOME": str(profile["xdg_data"]),
            "XDG_CACHE_HOME": str(profile["xdg_cache"]),
            "XDG_STATE_HOME": str(profile["xdg_state"]),
            "TMPDIR": str(profile["tmp"]),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        command = [
            str(binary), "serve", "--port", "0", "--db", str(profile["control"] / "sessions.sqlite"),
            "--directory", str(profile["root"]), "--base-url",
            "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
            "--model", "goal-model", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--model-route", "openai-chat", "--tool-policy", "none",
            "--max-steps", "4", "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(profile["empty"]),
        ]
        if effect:
            plugin_file = self.install_accounting_plugin(profile, case)
            env["NODE_PATH"] = str(profile["root"] / "node_modules")
            command.extend(("--plugin-mode", "effect", "--plugin", str(plugin_file)))
        self.server = subprocess.Popen(command, cwd=profile["root"], env=env,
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
        self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")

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
        req = urllib.request.Request(self.base_url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                raw = response.read()
                parsed = json.loads(raw) if raw else None
                return response.status, raw, parsed
        except urllib.error.HTTPError as error:
            raw = error.read()
            parsed = json.loads(raw) if raw else None
            return error.code, raw, parsed

    def response_data(self, response):
        return response.get("data", response) if isinstance(response, dict) else response

    def location_query(self, root):
        return urllib.parse.urlencode({"location[directory]": str(root)})

    def get_json(self, path, timeout=10):
        status, _raw, value = self.request("GET", path, timeout=timeout)
        self.assertEqual(status, 200, "public GET request failed")
        return value

    def wait_goal_command(self, root, deadline):
        path = "/api/command?" + self.location_query(root)
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.request("GET", path, timeout=min(10, remaining))
            self.assertEqual(status, 200, "public command discovery failed")
            commands = self.response_data(response)
            if isinstance(commands, list) and any(isinstance(item, dict) and item.get("name") == "goal"
                                                  for item in commands):
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("goal command did not register before deadline")

    def create_session(self, root, title, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "Session creation exceeded scenario watchdog")
        body = {"title": title, "location": {"directory": str(root)}}
        status, _raw, response = self.request(
            "POST", "/api/session?" + self.location_query(root), body,
            timeout=min(10, remaining),
        )
        self.assertEqual(status, 200, "Session creation failed")
        value = self.response_data(response)
        session_id = value.get("id") if isinstance(value, dict) else None
        self.assertTrue(isinstance(session_id, str) and session_id, "Session ID was missing")
        return session_id

    def session_path(self, session_id, suffix=""):
        return "/api/session/" + urllib.parse.quote(session_id, safe="") + suffix

    def invoke_goal(self, root, session_id, text, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "goal command exceeded scenario watchdog")
        status, raw, _response = self.request(
            "POST", self.session_path(session_id, "/command?" + self.location_query(root)),
            {"name": "goal", "text": text}, timeout=min(10, remaining),
        )
        self.assertEqual(status, 204, "goal command did not return HTTP 204")
        self.assertEqual(raw, b"", "204 goal command returned a body")

    def wait_request_count(self, count, deadline):
        while time.monotonic() < deadline:
            with self.model.lock:
                actual = len(self.model.requests)
            self.assertLessEqual(actual, count, "unexpected extra model request")
            if actual == count:
                return
            time.sleep(0.02)
        self.fail("expected model requests did not arrive before deadline")

    def wait_responses(self, count, deadline):
        self.wait_request_count(count, deadline)
        with self.model.lock:
            records = list(self.model.requests)
        for record in records:
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "model response wait exceeded scenario watchdog")
            self.assertTrue(record["completed"].wait(remaining), "model response did not complete before deadline")

    def assert_requests(self, expected, deadline):
        self.wait_responses(len(expected), deadline)
        with self.model.lock:
            actual = [record["body"] for record in self.model.requests]
        self.assertEqual(len(actual), len(expected), "model request count mismatch")
        for index, (request, wanted) in enumerate(zip(actual, expected)):
            messages = request.get("messages")
            self.assertTrue(isinstance(messages, list), "model request messages was not an array")
            self.assertTrue(all(isinstance(message, dict) for message in messages),
                            "model request contained a non-object message")
            projected = [{"role": message.get("role"), "content": message.get("content")}
                         for message in messages
                         if message.get("role") != "system"]
            self.assertTrue(self.json_types_equal(wanted["messages"], projected),
                            "projected model messages differed at request " + str(index))
        return actual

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

    def wait_idle(self, root, deadline):
        path = "/api/session/active?" + self.location_query(root)
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.request("GET", path, timeout=min(10, remaining))
            self.assertEqual(status, 200, "active-session read failed")
            if self.response_data(response) == {}:
                return
            time.sleep(min(0.03, max(0, deadline - time.monotonic())))
        self.fail("Sessions did not become idle before watchdog")

    def get_history(self, root, session_id, deadline):
        self.wait_idle(root, deadline)
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "history read exceeded scenario watchdog")
        path = self.session_path(session_id, "/message?order=asc&limit=100&" + self.location_query(root))
        status, _raw, response = self.request("GET", path, timeout=min(10, remaining))
        self.assertEqual(status, 200, "Session history was not available")
        value = self.response_data(response)
        self.assertTrue(isinstance(value, list), "Session history was not an array")
        return value

    def check_goal_history(self, case, history, reminder_text):
        synthetic = [message for message in history
                     if isinstance(message, dict) and message.get("type") == "synthetic"]
        self.assertEqual(len(synthetic), len(case["synthetic"]), "synthetic goal message count mismatch")
        goal_ids = []
        for actual, expected in zip(synthetic, case["synthetic"]):
            self.assertEqual(actual.get("text"), expected.get("text"))
            if "description" in expected:
                self.assertEqual(actual.get("description"), expected["description"])
            else:
                self.assertNotIn("description", actual, "continuation synthetic unexpectedly had description")
            metadata = actual.get("metadata")
            self.assertTrue(isinstance(metadata, dict), "synthetic goal metadata was missing")
            self.assertEqual(metadata.get("source"), "goal")
            goal_id = metadata.get("goalID")
            self.assertTrue(isinstance(goal_id, str) and goal_id, "synthetic goalID was missing")
            goal_ids.append(goal_id)
        self.assertEqual(goal_ids[0], goal_ids[1], "synthetic entries had different goal IDs")

        json_goal_responses = [request["response"] for request in case["requests"]
                               if isinstance(request.get("response"), str)
                               and request["response"].lstrip().startswith("{")]
        persisted_texts = []
        all_history_texts = []
        for message in history:
            if not isinstance(message, dict):
                continue
            if isinstance(message.get("text"), str):
                all_history_texts.append(message["text"])
                if message.get("type") != "synthetic":
                    persisted_texts.append(message["text"])
            for block in message.get("content", []):
                if isinstance(block, dict) and isinstance(block.get("text"), str):
                    all_history_texts.append(block["text"])
                    if message.get("type") != "synthetic":
                        persisted_texts.append(block["text"])
        self.assertTrue(isinstance(reminder_text, str) and reminder_text,
                        "public reminder reference text was missing")
        self.assertNotIn(reminder_text, all_history_texts,
                         "full reference reminder text was persisted in Session history")
        for response in json_goal_responses:
            self.assertNotIn(response, persisted_texts,
                             "goal validation JSON response was persisted in Session history")
        for expected in case["synthetic"]:
            self.assertNotIn(expected["text"], persisted_texts,
                             "full goal reminder text was duplicated outside its synthetic entry")
        for request in case["requests"]:
            if request.get("kind") != "review":
                continue
            user_messages = [message for message in request.get("messages", [])
                             if isinstance(message, dict) and message.get("role") == "user"]
            self.assertTrue(user_messages, "goal review request had no user prompt")
            review_prompt = user_messages[-1].get("content")
            self.assertTrue(isinstance(review_prompt, str), "goal review prompt was not text")
            self.assertNotIn(review_prompt, persisted_texts,
                             "goal validation request was persisted in Session history")

    def capture_bridge_profiles(self, profile):
        values = [path for path in profile["tmp"].iterdir()
                  if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(values, "no bridge profile existed before Native close")
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in values),
                        "bridge profile was not an ordinary directory")
        return values

    def close_product(self, profile):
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
        self.assertEqual(self.server.wait(timeout=remaining), 0, "product exit code mismatch")
        self.reader.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.reader.is_alive(), "product output reader did not reach EOF")
        while time.monotonic() < deadline:
            current = [path for path in profile["tmp"].iterdir()
                       if path.name.startswith("opencode-rust-bridge-")]
            if not current and all(not path.exists() for path in profiles):
                self.assertLessEqual(time.monotonic() - started, 10)
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profile remained after Native close")

    def get_fixture(self):
        path = self.required_path("OPENCODE_TEST_GOAL_INSTRUCTIONS")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), CASES_SHA256,
                         "public goal-instructions fixture SHA-256 mismatch")
        fixture = json.loads(raw)
        self.assertTrue(isinstance(fixture, dict) and isinstance(fixture.get("cases"), list)
                        and len(fixture["cases"]) == 2, "public goal fixture shape mismatch")
        return fixture["cases"]

    def assert_session_identity(self, profile, session_id, title, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "Session identity read exceeded scenario watchdog")
        value = self.response_data(self.get_json(
            self.session_path(session_id), timeout=min(10, remaining),
        ))
        self.assertTrue(isinstance(value, dict), "Session response data was not an object")
        self.assertEqual(value.get("id"), session_id)
        self.assertEqual(value.get("title"), title)
        location = value.get("location")
        self.assertTrue(isinstance(location, dict), "Session location was not an object")
        self.assertEqual(location.get("directory"), str(profile["root"]),
                         "Session location changed from ROOT")

    def goal_rpc(self, session_id, deadline):
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "goal RPC exceeded scenario watchdog")
        status, _raw, response = self.request(
            "POST", "/api/rpc/opencode.goal/get", {"input": {"sessionID": session_id}},
            timeout=min(10, remaining),
        )
        self.assertEqual(status, 200, "public goal RPC failed")
        value = self.response_data(response)
        self.assertTrue(isinstance(value, dict), "goal RPC response was not an object")
        output = value.get("output")
        self.assertTrue(isinstance(output, dict), "goal RPC output was missing")
        return output

    def run_goal_command_until_held(self, profile, case, effect=False):
        self.model.configure([request["response"] for request in case["requests"]], hold_first=True)
        self.start_product(profile, case, effect=effect)
        deadline = time.monotonic() + 35
        self.wait_goal_command(profile["root"], deadline)
        session_title = "Goal instructions fixture"
        session_id = self.create_session(profile["root"], session_title, deadline)
        self.invoke_goal(profile["root"], session_id, case["text"], deadline)
        self.wait_request_count(1, deadline)
        with self.model.lock:
            first = self.model.requests[0]
        self.assertFalse(first["completed"].is_set(), "first SSE response was not held")
        return session_id, session_title, first, deadline

    def test_goal_command_instructions_and_rpc(self):
        cases = self.get_fixture()
        case = cases[0]
        reminder_text = cases[1]["requests"][1]["messages"][1]["content"]
        profile = self.make_profile("goal-command")
        try:
            session_id, title, first, deadline = self.run_goal_command_until_held(profile, case)
            output = self.goal_rpc(session_id, deadline)
            self.assertEqual(output.get("objective"), case["objective"])
            self.assertEqual(output.get("status"), "active")
            self.assertFalse(first["completed"].is_set(), "first SSE response completed before goal RPC")
            self.assertEqual(self.model_count(), 1, "goal RPC caused another model request")
            self.model.release_first.set()
            self.assert_requests(case["requests"], deadline)
            history = self.get_history(profile["root"], session_id, deadline)
            self.check_goal_history(case, history, reminder_text)
            self.assertEqual(self.model_count(), len(case["requests"]),
                             "unexpected model request appeared after goal session became idle")
            self.assert_session_identity(profile, session_id, title, deadline)
        except BaseException:
            raise
        else:
            self.assertIsNone(self.server.poll(), "product exited before Native close")
            self.close_product(profile)

    def model_count(self):
        with self.model.lock:
            return len(self.model.requests)

    def test_goal_compaction_and_queued_continuation(self):
        cases = self.get_fixture()
        case = cases[1]
        reminder_text = case["requests"][1]["messages"][1]["content"]
        profile = self.make_profile("goal-compaction")
        try:
            session_id, session_title, first, deadline = self.run_goal_command_until_held(
                profile, case, effect=True,
            )
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "compact request exceeded scenario watchdog")
            compact_path = self.session_path(session_id, "/compact?" + self.location_query(profile["root"]))
            status, _raw, compact_response = self.request("POST", compact_path, {"delivery": "steer"},
                                                          timeout=min(10, remaining))
            self.assertEqual(status, 200, "compaction operation was not admitted")
            compact_data = self.response_data(compact_response)
            self.assertTrue(isinstance(compact_data, dict), "compaction POST response data was not an object")
            compaction_id = compact_data.get("id")
            self.assertTrue(isinstance(compaction_id, str) and compaction_id,
                            "compaction POST response ID was missing")

            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "continuation prompt exceeded scenario watchdog")
            prompt_path = self.session_path(session_id, "/prompt?" + self.location_query(profile["root"]))
            status, _raw, prompt_response = self.request(
                "POST", prompt_path,
                {"text": "Carry on", "delivery": "steer", "resume": False},
                timeout=min(10, remaining),
            )
            self.assertEqual(status, 200, "continuation prompt was not admitted")
            prompt_data = self.response_data(prompt_response)
            self.assertTrue(isinstance(prompt_data, dict), "continuation POST response data was not an object")
            prompt_id = prompt_data.get("id")
            self.assertTrue(isinstance(prompt_id, str) and prompt_id, "continuation POST response ID was missing")
            self.assertNotEqual(compaction_id, prompt_id, "compaction and prompt IDs were not distinct")

            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "queued inbox read exceeded scenario watchdog")
            inbox_path = self.session_path(session_id, "/inbox?" + self.location_query(profile["root"]))
            inbox = self.response_data(self.get_json(inbox_path, timeout=min(10, remaining)))
            self.assertTrue(isinstance(inbox, list), "compaction and continuation inbox was not a list")
            self.assertEqual(len(inbox), 2, "both steered control items were not present in the inbox")
            self.assertTrue(all(isinstance(item, dict) for item in inbox), "inbox contains a non-object item")
            ids = [item.get("id") for item in inbox]
            self.assertTrue(all(isinstance(item_id, str) and item_id for item_id in ids),
                            "a steered inbox item had no ID")
            self.assertEqual(ids, [compaction_id, prompt_id], "inbox order/IDs differed from POST acceptance order")
            self.assertTrue(all(item.get("sessionID") == session_id for item in inbox),
                            "a steered inbox item belonged to another Session")
            self.assertTrue(all(item.get("delivery") == "steer" for item in inbox),
                            "compact and Carry on inbox items were not steered")
            self.assertEqual(inbox[0].get("type"), "compaction", "compaction inbox item was not first")
            user_item = inbox[1]
            self.assertEqual(user_item.get("type"), "user", "Carry on was not second in the inbox")
            user_payload = user_item.get("payload")
            self.assertTrue(isinstance(user_payload, dict), "Carry on inbox payload was missing")
            self.assertEqual(user_payload.get("text"), "Carry on")
            output = self.goal_rpc(session_id, deadline)
            self.assertEqual(output.get("objective"), case["objective"])
            self.assertEqual(output.get("status"), "active")
            self.assertEqual(self.model_count(), 1, "queued steers ran before the held model response")
            self.assertFalse(first["completed"].is_set(), "first SSE response was not held through both steers")

            self.model.release_first.set()
            model_requests = self.assert_requests(case["requests"], deadline)
            initial_instruction = case["synthetic"][0]["text"]
            new_context = model_requests[1].get("messages", [])
            new_context_text = [message.get("content") for message in new_context
                                if isinstance(message, dict) and isinstance(message.get("content"), str)]
            self.assertNotIn(initial_instruction, new_context_text,
                             "initial goal instruction remained in the post-compaction model context")
            history = self.get_history(profile["root"], session_id, deadline)
            self.check_goal_history(case, history, reminder_text)
            self.assertEqual(self.model_count(), len(case["requests"]),
                             "unexpected model request appeared after compaction completed")
            carry = [message for message in history if isinstance(message, dict)
                     and message.get("type") == "user" and message.get("text") == "Carry on"]
            self.assertEqual(len(carry), 1, "Carry on was not delivered exactly once")
            compactions = [message for message in history if isinstance(message, dict)
                           and message.get("type") == "compaction"]
            self.assertEqual(len(compactions), 1, "completed compaction history entry was missing")
            self.assertEqual(compactions[0].get("status"), "completed")
            self.assertEqual(compactions[0].get("summary"), case["summary"])
            self.assertEqual(compactions[0].get("id"), compaction_id)
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "post-compaction inbox read exceeded scenario watchdog")
            inbox_after = self.response_data(self.get_json(inbox_path, timeout=min(10, remaining)))
            self.assertEqual(inbox_after, [], "inbox was not empty after compaction and continuation")
            self.assert_session_identity(profile, session_id, session_title, deadline)
        except BaseException:
            raise
        else:
            self.assertIsNone(self.server.poll(), "product exited before Native close")
            self.close_product(profile)

    def test_goal_pauses_after_three_nonprogress_rounds(self):
        profile = self.make_profile("goal-stalled")
        objective = "Fix parser tests"
        responses = [
            "STALL_WORK_1",
            '{"verdict":"continue","reason":"Two tests fail."}',
            "STALL_WORK_2",
            '{"verdict":"continue","reason":"One test fails."}',
            "STALL_WORK_3",
            '{"verdict":"continue","reason":"The lint step fails."}',
        ]
        self.model.configure(responses, hold_first=False)
        self.start_product(profile, {}, effect=False)
        deadline = time.monotonic() + 35
        try:
            self.wait_goal_command(profile["root"], deadline)
            title = "No progress fixture"
            session_id = self.create_session(profile["root"], title, deadline)
            self.invoke_goal(profile["root"], session_id, objective, deadline)
            self.wait_responses(len(responses), deadline)
            with self.model.lock:
                records = list(self.model.requests)
            self.assertEqual([record["response"] for record in records], responses,
                             "worker and goal-check responses did not alternate as specified")
            self.wait_idle(profile["root"], deadline)
            self.assertEqual(self.model_count(), 6, "goal produced a fourth round")

            inbox_path = self.session_path(session_id, "/inbox?" + self.location_query(profile["root"]))
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "paused inbox read exceeded scenario watchdog")
            inbox = self.response_data(self.get_json(inbox_path, timeout=min(10, remaining)))
            self.assertEqual(inbox, [], "paused goal left input in the inbox")

            output = self.goal_rpc(session_id, deadline)
            self.assertEqual(output.get("status"), "paused")
            self.assertEqual(output.get("reason"), "Not making progress: The lint step fails.")
            self.assertEqual(self.model_count(), 6, "goal RPC caused another model request")

            history = self.get_history(profile["root"], session_id, deadline)
            synthetic = [message for message in history
                         if isinstance(message, dict) and message.get("type") == "synthetic"]
            self.assertEqual(len(synthetic), 3,
                             "history did not retain the initial instruction and exactly two continuations")
            self.assertTrue(isinstance(synthetic[0].get("text"), str)
                            and objective in synthetic[0]["text"],
                            "initial goal instruction was not retained in history")
            synthetic_texts = [message.get("text") for message in synthetic]
            self.assertTrue(all(isinstance(text, str) and text for text in synthetic_texts),
                            "a retained goal continuation had no text")
            self.assertTrue(all(text != synthetic_texts[0] for text in synthetic_texts[1:]),
                            "goal continuation duplicated the initial instruction")
            goal_ids = []
            for message in synthetic:
                metadata = message.get("metadata")
                self.assertTrue(isinstance(metadata, dict), "synthetic goal metadata was missing")
                self.assertEqual(metadata.get("source"), "goal")
                goal_id = metadata.get("goalID")
                self.assertTrue(isinstance(goal_id, str) and goal_id, "synthetic goalID was missing")
                goal_ids.append(goal_id)
            self.assertEqual(len(set(goal_ids)), 1, "goal continuation IDs were inconsistent")

            persisted_texts = []
            for message in history:
                if not isinstance(message, dict) or message.get("type") == "synthetic":
                    continue
                if isinstance(message.get("text"), str):
                    persisted_texts.append(message["text"])
                for block in message.get("content", []):
                    if isinstance(block, dict) and isinstance(block.get("text"), str):
                        persisted_texts.append(block["text"])
            review_texts = []
            for record in records[1::2]:
                user_messages = [message for message in record["body"].get("messages", [])
                                 if isinstance(message, dict) and message.get("role") == "user"]
                self.assertTrue(user_messages, "goal-check request had no user instruction")
                self.assertIsInstance(user_messages[-1].get("content"), str)
                review_texts.append(user_messages[-1]["content"])
            for text in review_texts:
                self.assertNotIn(text, persisted_texts, "goal-check request was persisted in history")
            for response in responses[1::2]:
                self.assertNotIn(response, persisted_texts, "goal-check JSON answer was persisted in history")

            self.assert_session_identity(profile, session_id, title, deadline)
            self.assertEqual(self.model_count(), 6, "a model request occurred after paused history was read")
        except BaseException:
            raise
        else:
            self.assertIsNone(self.server.poll(), "product exited before Native close")
            self.close_product(profile)


if __name__ == "__main__":
    unittest.main()
