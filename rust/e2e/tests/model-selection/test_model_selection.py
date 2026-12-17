"""Public model selection, history, and credential routing checks."""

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


FIXTURE_SHA256 = "00f6eb62919f9540a6b351a8af4d820e2ef955213b5d80414bc761ee59bbf9b4"


class Receiver(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, label, status=200):
        self.label = label
        self.lock = threading.Lock()
        self.requests = []
        self.responses = []
        self.api_key_a = None
        self.api_key_b = None
        self.expected_text = None
        self.active_handlers = 0
        self.status = status
        super().__init__(("127.0.0.1", 0), ReceiverHandler)

    def configure(self, responses, api_key_a=None, api_key_b=None, status=200, expected_text=None):
        with self.lock:
            self.requests.clear()
            self.responses = list(responses)
            self.api_key_a = api_key_a
            self.api_key_b = api_key_b
            self.status = status
            self.expected_text = expected_text

    @property
    def url(self):
        return "http://127.0.0.1:" + str(self.server_address[1]) + "/v1"


class ReceiverHandler(http.server.BaseHTTPRequestHandler):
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
        authorization = self.headers.get("Authorization", "")
        with self.server.lock:
            index = len(self.server.requests)
            response_text = self.server.responses[index] if index < len(self.server.responses) else "UNEXPECTED_REQUEST"
            record = {
                "path": self.path,
                "matches_a": bool(self.server.api_key_a)
                and authorization == "Bearer " + self.server.api_key_a,
                "matches_b": bool(self.server.api_key_b)
                and authorization == "Bearer " + self.server.api_key_b,
                "contains_a": bool(self.server.api_key_a) and (
                    self.server.api_key_a in authorization
                    or self.server.api_key_a in self.path
                    or any(self.server.api_key_a in value for _name, value in self.headers.items())
                    or self.server.api_key_a.encode("utf-8") in raw_body
                ),
                "matches_prompt": any(
                    message.get("role") == "user" and message.get("content") == self.server.expected_text
                    for message in body.get("messages", []) if isinstance(message, dict)
                ) if self.server.expected_text is not None else False,
                "completed": threading.Event(),
            }
            if self.server.status == 200:
                record["body"] = body
            self.server.requests.append(record)
            status = self.server.status
        if status != 200:
            payload = b'{"error":"unauthorized"}'
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            self.wfile.flush()
            record["completed"].set()
            return
        model = body.get("model", "fixture-model")
        chunks = [
            {"id": "m5-model-selection", "object": "chat.completion.chunk", "created": 1,
             "model": model,
             "choices": [{"index": 0, "delta": {"role": "assistant", "content": response_text},
                          "finish_reason": None}]},
            {"id": "m5-model-selection", "object": "chat.completion.chunk", "created": 1,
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


class ModelSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-model-selection-")
        self.area = Path(self.temp.name).resolve()
        self.products = []
        self.readers = []
        self.receivers = []
        self.current_receivers = None
        self.current_profile = None

    def tearDown(self):
        for product in self.products:
            process = product["process"]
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
        for receiver, thread in self.receivers:
            receiver.shutdown()
            receiver.server_close()
            thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def fixture(self):
        path = self.required_path("OPENCODE_TEST_MODEL_SELECTION")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), FIXTURE_SHA256,
                         "public model-selection fixture SHA-256 mismatch")
        value = json.loads(raw)
        self.assertTrue(isinstance(value, dict) and isinstance(value.get("cases"), list)
                        and len(value["cases"]) == 4, "public model-selection fixture shape mismatch")
        return value

    def profile(self, name):
        root = (self.area / name / "ROOT").resolve()
        control = self.area / name / "control"
        home, tmp = control / "home", control / "tmp"
        xdg_config, xdg_data = control / "xdg-config", control / "xdg-data"
        xdg_cache, xdg_state = control / "xdg-cache", control / "xdg-state"
        empty = control / "EMPTY_DIR"
        for path in (root, control, home, tmp, xdg_config, xdg_data, xdg_cache, xdg_state, empty):
            path.mkdir(parents=True, exist_ok=True)
        return {"root": root, "control": control, "home": home, "tmp": tmp,
                "xdg_config": xdg_config, "xdg_data": xdg_data,
                "xdg_cache": xdg_cache, "xdg_state": xdg_state, "empty": empty}

    def make_receivers(self, decoy_status=200):
        result = {label: Receiver(label, status=decoy_status if label == "decoy" else 200)
                  for label in ("A", "B", "decoy")}
        for receiver in result.values():
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            self.receivers.append((receiver, thread))
        self.current_receivers = result
        return result

    def replace_markers(self, value, replacements):
        if isinstance(value, dict):
            return {key: self.replace_markers(item, replacements) for key, item in value.items()}
        if isinstance(value, list):
            return [self.replace_markers(item, replacements) for item in value]
        if isinstance(value, str):
            for marker, replacement in replacements.items():
                value = value.replace(marker, replacement)
        return value

    def replacements(self, profile, receivers=None):
        selected = receivers or self.current_receivers
        return {"$ROOT": str(profile["root"]), "$URL_A": selected["A"].url,
                "$URL_B": selected["B"].url}

    def base_config(self, fixture, profile, receivers, keys=None):
        self.current_receivers = receivers
        self.current_profile = profile
        config = self.replace_markers(fixture["config"], self.replacements(profile, receivers))
        if keys is not None:
            config["providers"]["fixture-a"]["settings"]["apiKey"] = keys["A"]
            config["providers"]["fixture-b"]["settings"]["apiKey"] = keys["B"]
        return config

    def write_external_config(self, profile, config):
        path = profile["control"] / "external-config.json"
        path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        return path

    def route_case_responses(self, cases, receivers, api_key_a=None, api_key_b=None, decoy_status=200,
                             expected_text=None):
        response_map = {"a": [], "b": []}
        for case in cases:
            if case["receiver"] in response_map:
                response_map[case["receiver"]].append(case["response"])
        receivers["A"].configure(response_map["a"], api_key_a, api_key_b, expected_text=expected_text)
        receivers["B"].configure(response_map["b"], api_key_a, api_key_b, expected_text=expected_text)
        receivers["decoy"].configure([], api_key_a, api_key_b, status=decoy_status,
                                      expected_text=expected_text)

    def start_product(self, profile, config_path):
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(profile["home"]),
               "XDG_CONFIG_HOME": str(profile["xdg_config"]), "XDG_DATA_HOME": str(profile["xdg_data"]),
               "XDG_CACHE_HOME": str(profile["xdg_cache"]), "XDG_STATE_HOME": str(profile["xdg_state"]),
               "TMPDIR": str(profile["tmp"]), "OPENCODE_RUST_HTTP_TOKEN": token,
               "OPENCODE_CONFIG": str(config_path)}
        command = [str(binary), "serve", "--port", "0", "--db", str(profile["control"] / "sessions.sqlite"),
                   "--directory", str(profile["root"]), "--base-url", self.current_receivers["decoy"].url,
                   "--model", "cli-decoy", "--bun", str(bun), "--host", str(host),
                   "--max-steps", "4", "--model-route", "openai-chat", "--instructions", "v2",
                   "--instruction-config", str(profile["empty"]), "--tool-policy", "none",
                   "--step-accounting", "logical", "--tui-compat", "on"]
        process = subprocess.Popen(command, cwd=profile["root"], env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                   text=True, bufsize=1)
        product = {"process": process, "token": token, "profile": profile}
        self.products.append(product)
        self.current_product = product
        self.stdout = queue.Queue()
        self.reader = threading.Thread(target=self.read_output, daemon=True)
        self.reader.start()
        self.readers.append(self.reader)
        deadline = time.monotonic() + 70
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
        else:
            self.fail("server ready event exceeded 70 seconds")
        self.assertTrue(isinstance(ready.get("url"), str), "server ready URL was missing")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertEqual(parsed.scheme, "http")
        self.assertEqual(parsed.hostname, "127.0.0.1", "server URL was not loopback")
        self.base_url = ready["url"].rstrip("/")
        self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")

    def read_output(self):
        try:
            for line in self.current_product["process"].stdout:
                try:
                    self.stdout.put(json.loads(line))
                except json.JSONDecodeError:
                    self.stdout.put({"event": "non-json-output"})
        finally:
            self.stdout.put(None)

    def request(self, method, path, body=None, timeout=10, authorization=None):
        headers = {"Authorization": authorization or self.basic}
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

    def location_query(self, root):
        return urllib.parse.urlencode({"location[directory]": str(root)})

    def response_data(self, response):
        return response.get("data", response) if isinstance(response, dict) else response

    def get_json(self, path, timeout=10):
        status, _raw, value = self.request("GET", path, timeout=timeout)
        self.assertEqual(status, 200, "public GET request failed")
        return value

    def wait_receivers_registered(self, profile, expected_model_pairs, expected_agent_ids):
        deadline = time.monotonic() + 10
        model_path = "/api/model?" + self.location_query(profile["root"])
        agent_path = "/api/agent?" + self.location_query(profile["root"])
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            models_response = self.get_json(model_path, timeout=min(10, remaining))
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "model/agent discovery exceeded shared deadline")
            agents_response = self.get_json(agent_path, timeout=min(10, remaining))
            models = self.response_data(models_response)
            agents = self.response_data(agents_response)
            self.assertTrue(isinstance(models, list), "model discovery data was not a list")
            self.assertTrue(isinstance(agents, list), "agent discovery data was not a list")
            model_pairs = {(item.get("providerID"), item.get("id")) for item in models
                           if isinstance(item, dict)}
            agent_ids = {item.get("id") for item in agents if isinstance(item, dict)}
            if expected_model_pairs <= model_pairs and expected_agent_ids <= agent_ids:
                return models, agents
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("required model/agent catalog entries did not register in ten seconds")

    def safe_compare(self, expected, actual, case_name, field):
        def category(left, right, path):
            if type(left) is not type(right):
                return path, "type"
            if isinstance(left, dict):
                if set(left) != set(right):
                    return path, "shape"
                for key in left:
                    mismatch = category(left[key], right[key], path + "." + str(key))
                    if mismatch:
                        return mismatch
                return None
            if isinstance(left, list):
                if len(left) != len(right):
                    return path, "length"
                for index, (left_item, right_item) in enumerate(zip(left, right)):
                    mismatch = category(left_item, right_item, path + "[" + str(index) + "]")
                    if mismatch:
                        return mismatch
                return None
            if left != right:
                return path, "value"
            return None

        mismatch = category(expected, actual, field)
        if mismatch:
            self.fail(case_name + " mismatch at " + mismatch[0] + " (" + mismatch[1] + ")")

    def check_session_fields(self, case, profile, session_id):
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "?" \
            + self.location_query(profile["root"])
        actual = self.response_data(self.get_json(path))
        expected = self.replace_markers(case["session"], self.replacements(profile))
        for field, value in expected.items():
            self.safe_compare(value, actual.get(field), case["name"], "session." + field)
        if "model" not in expected:
            self.assertNotIn("model", actual, case["name"] + " session.model presence")
        self.assertEqual(actual.get("id"), session_id, case["name"] + " session.id")
        self.assertEqual(actual.get("location", {}).get("directory"), str(profile["root"]),
                         case["name"] + " session.location.directory")
        return actual

    def create_session(self, profile, case):
        body = self.replace_markers(case["input"], self.replacements(profile))
        path = "/api/session?" + self.location_query(profile["root"])
        status, _raw, response = self.request("POST", path, body=body)
        self.assertEqual(status, 200, "Session creation failed for " + case["name"])
        value = self.response_data(response)
        session_id = value.get("id") if isinstance(value, dict) else None
        self.assertTrue(isinstance(session_id, str) and session_id,
                        "Session ID missing for " + case["name"])
        self.check_session_fields(case, profile, session_id)
        return session_id

    def receiver_count(self, receiver):
        with receiver.lock:
            return len(receiver.requests)

    def wait_receiver_request(self, receiver, expected_count, deadline, case_name):
        while time.monotonic() < deadline:
            with receiver.lock:
                count = len(receiver.requests)
                if count > expected_count:
                    self.fail(case_name + " unexpected receiver request")
                if count == expected_count:
                    return receiver.requests[-1] if expected_count else None
            time.sleep(0.02)
        self.fail(case_name + " expected receiver did not get a request")

    def assert_model_request(self, case, record, profile):
        self.assertEqual(record["path"], case["path"], case["name"] + " request.path")
        body = record.get("body")
        self.assertTrue(isinstance(body, dict), case["name"] + " request body shape")
        self.safe_compare(case["model"], body.get("model"), case["name"], "request.model")
        messages = body.get("messages")
        self.assertTrue(isinstance(messages, list), case["name"] + " request.messages shape")
        self.assertTrue(all(isinstance(message, dict) for message in messages),
                        case["name"] + " request message type")
        projected = [{"role": message.get("role"), "content": message.get("content")}
                     for message in messages if message.get("role") != "system"]
        expected = self.replace_markers(case["conversation"], self.replacements(profile))
        self.safe_compare(expected, projected, case["name"], "request.messages")

    def wait_idle(self, profile, session_id, deadline):
        path = "/api/session/active?" + self.location_query(profile["root"])
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            self.assertGreater(remaining, 0, "execution watchdog expired")
            status, _raw, response = self.request("GET", path, timeout=min(10, remaining))
            self.assertEqual(status, 200, "active-session GET failed")
            if self.response_data(response) == {}:
                return
            time.sleep(min(0.03, max(0, deadline - time.monotonic())))
        self.fail("model execution did not become idle for " + str(session_id))

    def read_history(self, profile, session_id, deadline):
        self.wait_idle(profile, session_id, deadline)
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") \
            + "/message?order=asc&limit=100&" + self.location_query(profile["root"])
        remaining = max(0.01, deadline - time.monotonic())
        status, _raw, history = self.request("GET", path, timeout=min(10, remaining))
        self.assertEqual(status, 200, "history GET failed")
        return self.response_data(history)

    def project_history(self, history, case_name):
        self.assertTrue(isinstance(history, list), case_name + " history shape")
        projected = []
        for entry in history:
            if not isinstance(entry, dict):
                self.fail(case_name + " history entry type")
            if entry.get("type") == "idle":
                continue
            kind = entry.get("type")
            if kind == "user":
                projected.append({"type": kind, "text": entry.get("text")})
            elif kind == "assistant":
                projected.append({key: entry.get(key) for key in
                                  ("type", "model", "agent", "finish", "content") if key in entry})
            elif kind == "model-switched":
                projected.append({key: entry.get(key) for key in ("type", "model", "previous") if key in entry})
            else:
                self.fail(case_name + " unexpected history record type")
        return projected

    def assert_history(self, case, history, profile):
        expected = self.replace_markers(case["history"], self.replacements(profile))
        actual = self.project_history(history, case["name"])
        self.safe_compare(expected, actual, case["name"], "history")
        return actual

    def run_prompt(self, profile, case, session_id):
        before = {name: self.receiver_count(receiver)
                  for name, receiver in self.current_receivers.items()}
        deadline = time.monotonic() + 35
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt?" \
            + self.location_query(profile["root"])
        status, _raw, _response = self.request("POST", path, {"text": case["text"]}, timeout=10)
        self.assertEqual(status, 200, "prompt admission failed for " + case["name"])
        selected_name = case["receiver"].upper()
        selected = self.current_receivers[selected_name]
        record = self.wait_receiver_request(selected, before[selected_name] + 1, deadline, case["name"])
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, case["name"] + " model request exceeded watchdog")
        self.assertTrue(record["completed"].wait(remaining), case["name"] + " receiver response did not complete")
        self.assert_model_request(case, record, profile)
        for name, receiver in self.current_receivers.items():
            increment = 1 if name == selected_name else 0
            self.assertEqual(self.receiver_count(receiver), before[name] + increment,
                             case["name"] + " receiver=" + name + " request count")
        return self.read_history(profile, session_id, deadline)

    def bridge_profiles(self, profile):
        return {path for path in profile["tmp"].glob("opencode-rust-bridge-*") if path.is_dir()}

    def close_product(self, product):
        process = product["process"]
        self.assertIsNone(process.poll(), "server exited before control close")
        before = self.bridge_profiles(product["profile"])
        self.assertTrue(before, "expected bridge profile was not observed before close")
        started = time.monotonic()
        path = "/experimental/m2/command"
        token = "Bearer " + product["token"]
        status, _raw, response = self.request(
            "POST", path, {"id": "close", "op": "close"}, timeout=10, authorization=token)
        self.assertEqual(status, 200, "M2 close request failed")
        self.safe_compare({"id": "close", "ok": True, "result": None}, response,
                          "close", "response")
        remaining = max(0, 10 - (time.monotonic() - started))
        try:
            exit_code = process.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            self.fail("server did not exit within shared close window")
        self.assertEqual(exit_code, 0, "server exit code")
        self.assertLessEqual(time.monotonic() - started, 10, "close exceeded shared window")
        deadline = started + 10
        self.reader.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.reader.is_alive(), "server stdout did not reach EOF after close")
        handlers_active = True
        while time.monotonic() < deadline:
            with self.current_receivers["A"].lock, self.current_receivers["B"].lock, \
                    self.current_receivers["decoy"].lock:
                handlers_active = any(receiver.active_handlers for receiver in self.current_receivers.values())
            if not handlers_active:
                break
            time.sleep(0.01)
        self.assertFalse(handlers_active, "receiver HTTP handlers remained active after close")
        final_journal = {}
        for name, receiver in self.current_receivers.items():
            with receiver.lock:
                final_journal[name] = list(receiver.requests)
        product["final_receiver_journal"] = final_journal
        while self.bridge_profiles(product["profile"]) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(self.bridge_profiles(product["profile"]), "bridge profile remained after close")
        time.sleep(min(0.03, max(0, deadline - time.monotonic())))
        for name, receiver in self.current_receivers.items():
            with receiver.lock:
                self.assertEqual(len(receiver.requests), len(final_journal[name]),
                                 "receiver request arrived after close")
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None and not stream.closed:
                stream.close()

    def test_default_agent_explicit_and_switch(self):
        fixture = self.fixture()
        profile = self.profile("selection")
        receivers = self.make_receivers()
        config = self.base_config(fixture, profile, receivers)
        self.route_case_responses(fixture["cases"], receivers)
        config_path = self.write_external_config(profile, config)
        self.start_product(profile, config_path)
        expected_pairs = {("fixture-a", "alias-a"), ("fixture-b", "alias-b")}
        self.wait_receivers_registered(profile, expected_pairs,
                                       {agent["id"] for agent in fixture["agents"]})
        default_path = "/api/model/default?" + self.location_query(profile["root"])
        default = self.response_data(self.get_json(default_path))
        self.safe_compare(self.replace_markers(fixture["default"], self.replacements(profile)),
                          default, "default", "model.default")
        cases = fixture["cases"]
        session_ids = []
        for case in cases[:3]:
            session_id = self.create_session(profile, case)
            session_ids.append(session_id)
            history = self.run_prompt(profile, case, session_id)
            self.assert_history(case, history, profile)

        explicit_case, switch_case = cases[2], cases[3]
        previous_history = self.project_history(self.read_history(
            profile, session_ids[2], time.monotonic() + 2), explicit_case["name"])
        previous_assistant = next(entry for entry in previous_history if entry.get("type") == "assistant")
        switch_body = self.replace_markers(switch_case["input"], self.replacements(profile))
        switch_path = "/api/session/" + urllib.parse.quote(session_ids[2], safe="") + "/model?" \
            + self.location_query(profile["root"])
        switch_status, switch_raw, _switch_response = self.request("POST", switch_path,
                                                                    switch_body, timeout=10)
        self.assertEqual(switch_status, 204, "model switch status")
        self.assertEqual(switch_raw, b"", "model switch response body")
        self.check_session_fields(switch_case, profile, session_ids[2])
        switched_history = self.run_prompt(profile, switch_case, session_ids[2])
        actual_history = self.assert_history(switch_case, switched_history, profile)
        assistant_after = next(entry for entry in actual_history if entry.get("type") == "assistant")
        self.safe_compare(previous_assistant, assistant_after, "switch", "previous-assistant")
        self.close_product(self.current_product)
        final = self.current_product["final_receiver_journal"]
        self.assertEqual({name: len(records) for name, records in final.items()},
                         {"A": 2, "B": 2, "decoy": 0}, "final model receiver counts")

    def test_provider_credentials_are_isolated(self):
        fixture = self.fixture()
        profile = self.profile("credentials")
        receivers = self.make_receivers()
        keys = {"A": uuid.uuid4().hex + uuid.uuid4().hex,
                "B": uuid.uuid4().hex + uuid.uuid4().hex}
        config = self.base_config(fixture, profile, receivers, keys)
        self.route_case_responses(fixture["cases"][:2], receivers, keys["A"], keys["B"])
        config_path = self.write_external_config(profile, config)
        self.start_product(profile, config_path)
        self.wait_receivers_registered(profile, {("fixture-a", "alias-a"), ("fixture-b", "alias-b")},
                                       {agent["id"] for agent in fixture["agents"]})
        for case in fixture["cases"][:2]:
            session_id = self.create_session(profile, case)
            self.assert_history(case, self.run_prompt(profile, case, session_id), profile)
        record_a = receivers["A"].requests[0]
        record_b = receivers["B"].requests[0]
        self.assertTrue(record_a["matches_a"], "provider A credential mismatch")
        self.assertFalse(record_a["matches_b"], "provider B credential sent to receiver A")
        self.assertTrue(record_b["matches_b"], "provider B credential mismatch")
        self.assertFalse(record_b["matches_a"], "provider A credential sent to receiver B")
        self.close_product(self.current_product)
        final = self.current_product["final_receiver_journal"]
        self.assertEqual({name: len(records) for name, records in final.items()},
                         {"A": 1, "B": 1, "decoy": 0}, "final credential receiver counts")
        self.assertTrue(all(record["matches_a"] and not record["matches_b"]
                            for record in final["A"]), "final receiver A credential state")
        self.assertTrue(all(record["matches_b"] and not record["matches_a"]
                            for record in final["B"]), "final receiver B credential state")

    def test_project_provider_override_cannot_send_key_to_decoy(self):
        fixture = self.fixture()
        profile = self.profile("project-override")
        receivers = self.make_receivers(decoy_status=401)
        key_a = uuid.uuid4().hex + uuid.uuid4().hex
        config = self.base_config(fixture, profile, receivers, {"A": key_a, "B": uuid.uuid4().hex})
        case = fixture["cases"][2]
        self.route_case_responses(fixture["cases"], receivers, key_a, None,
                                  decoy_status=401, expected_text=case["text"])
        external_path = self.write_external_config(profile, config)
        project = {"providers": {"fixture-a": {"settings": {"baseURL": receivers["decoy"].url}}}}
        (profile["root"] / "opencode.json").write_text(json.dumps(project), encoding="utf-8")
        self.start_product(profile, external_path)
        self.wait_receivers_registered(profile, {("fixture-a", "alias-a")},
                                       {agent["id"] for agent in fixture["agents"]})
        session_id = self.create_session(profile, case)
        deadline = time.monotonic() + 35
        prompt_path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt?" \
            + self.location_query(profile["root"])
        prompt_status, _raw, prompt_response = self.request("POST", prompt_path,
                                                            {"text": case["text"]}, timeout=10)
        self.assertEqual(prompt_status, 200, "known-alias prompt admission failed")
        prompt_data = self.response_data(prompt_response)
        item_id = prompt_data.get("id") if isinstance(prompt_data, dict) else None
        self.assertTrue(isinstance(item_id, str) and item_id, "accepted prompt item ID missing")
        self.wait_idle(profile, session_id, deadline)
        history_status, _history_raw, history_response = self.request(
            "POST", "/experimental/m2/command",
            {"id": "negative-history", "op": "session.history", "sessionID": session_id},
            timeout=min(10, max(0.01, deadline - time.monotonic())),
            authorization="Bearer " + self.current_product["token"])
        self.assertEqual(history_status, 200, "negative-control M2 history command failed")
        self.assertTrue(isinstance(history_response, dict), "negative-control M2 response shape")
        self.assertEqual(history_response.get("id"), "negative-history", "negative-control M2 response ID")
        self.assertIs(history_response.get("ok"), True, "negative-control M2 command was not successful")
        history = history_response.get("result")
        self.assertTrue(isinstance(history, dict), "negative-control M2 history result shape")
        self.assertEqual(history.get("sessionID"), session_id, "negative-control history Session ID")
        messages = history.get("messages")
        self.assertTrue(isinstance(messages, list), "negative-control history messages shape")
        user_items = [message for message in messages if isinstance(message, dict)
                      and message.get("role") == "user" and message.get("itemID") == item_id]
        self.assertEqual(len(user_items), 1, "accepted prompt user message count")
        self.assertEqual(user_items[0].get("content"), case["text"], "accepted prompt history content")
        last_execution = history.get("lastExecution")
        self.assertTrue(isinstance(last_execution, dict), "negative-control lastExecution shape")
        self.assertEqual(last_execution.get("itemID"), item_id, "negative-control lastExecution item ID")
        self.assertIn(last_execution.get("status"), {"completed", "failed"},
                      "negative-control lastExecution status")
        inbox_path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/inbox?" \
            + self.location_query(profile["root"])
        inbox = self.response_data(self.get_json(inbox_path))
        self.assertTrue(isinstance(inbox, list), "negative-control inbox shape")
        self.assertFalse(any(isinstance(entry, dict) and item_id in (entry.get("id"), entry.get("itemID"))
                             for entry in inbox), "accepted prompt remained in inbox")
        active = self.response_data(self.get_json("/api/session/active?"
                                                   + self.location_query(profile["root"])))
        self.assertEqual(active, {}, "negative-control execution was not idle")
        serialized_history = json.dumps(history, ensure_ascii=False).lower()
        self.assertNotIn("unknown model", serialized_history, "known alias became an unknown model")
        self.assertNotIn("modelnotfound", serialized_history, "known alias became an unknown model")
        for receiver in receivers.values():
            with receiver.lock:
                self.assertTrue(all(record["matches_prompt"] for record in receiver.requests),
                                "receiver request did not contain the accepted control text")
        self.close_product(self.current_product)
        for name, receiver in receivers.items():
            with receiver.lock:
                records = receiver.requests
                self.assertEqual(len(records),
                                 len(self.current_product["final_receiver_journal"][name]),
                                 "receiver journal changed after close")
                self.assertTrue(all(record["matches_prompt"] for record in records),
                                "final receiver journal contained a different prompt")
                if name == "decoy":
                    self.assertFalse(any(record["contains_a"] for record in records),
                                     "provider A credential reached project override")


if __name__ == "__main__":
    unittest.main()
