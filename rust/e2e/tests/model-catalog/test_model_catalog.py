"""Public HTTP checks for complete model and provider catalog responses."""

import base64
import copy
import gzip
import hashlib
import http.server
import json
import os
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


FIXTURE_SHA256 = "78ccff673ecdcb2477e29a4afcfba7884f20a5e34afdc64de2c2deada55a1eca"
EXPECTED_COUNTS = {
    "/api/provider": 3,
    "/api/model": 28,
    "/api/model?types=chat": 28,
    "/api/model?types=image": 1,
    "/api/model?types=decision": 2,
    "/api/model?types=chat&types=image&types=decision": 31,
    "/api/model?types=chat&types=chat": 28,
}
PROVIDER_ID = "fixture-catalog"
MODEL_ID = "chat-new"
RENAMED_PROVIDER_ID = "fixture-catalog-mc04"
RENAMED_MODEL_ID = "chat-new-mc04"
RENAMED_MODEL_ID_ON_WIRE = "wire-chat-new-mc04"
RENAMED_MODEL_NAME = "Catalog New Renamed"
RENAMED_COST_INPUT = [{"input": 0.125, "output": 0.375}]
RENAMED_COST = [{"input": 0.125, "output": 0.375, "cache": {"read": 0, "write": 0}}]
MODEL_PROVIDER_URL = "http://127.0.0.1:19099/v1"


class ProviderState:
    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []


def provider_handler(state):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            with state.lock:
                state.requests.append((self.path, body))
            self.send_error(500)

        def log_message(self, format, *args):
            return

    return Handler


class ModelCatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-model-catalog-")
        self.root = Path(self.temp.name).resolve()
        self.fixture_path = Path(__file__).resolve().parent / "public.json.gz"
        fixture_bytes = self.fixture_path.read_bytes()
        self.assertEqual(hashlib.sha256(fixture_bytes).hexdigest(), FIXTURE_SHA256)
        self.fixture = json.loads(gzip.decompress(fixture_bytes).decode("utf-8"))
        self.assertEqual(self.fixture["version"], "2.3.2")
        self.provider_state = ProviderState()
        self.provider = http.server.ThreadingHTTPServer(("127.0.0.1", 19099), provider_handler(self.provider_state))
        self.provider.daemon_threads = True
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.process = None

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=2)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=3)
        if self.process is not None and self.process.stdout is not None:
            self.process.stdout.close()
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=3)
        self.temp.cleanup()

    def auth(self, token):
        value = base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")
        return "Basic " + value

    def read_ready(self, timeout=70):
        selector = selectors.DefaultSelector()
        selector.register(self.process.stdout, selectors.EVENT_READ)
        buffer = bytearray()
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                if not selector.select(max(0, deadline - time.monotonic())):
                    break
                buffer.extend(os.read(self.process.stdout.fileno(), 4096))
                newline = buffer.find(b"\n")
                if newline >= 0:
                    try:
                        value = json.loads(bytes(buffer[:newline]))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        self.fail("serve emitted a non-JSON ready line")
                    self.assertEqual(value.get("event"), "ready")
                    self.assertTrue(value.get("url"))
                    return value["url"].rstrip("/")
            self.fail("serve ready event not received within 70 seconds")
        finally:
            selector.close()

    def start_profile(self, name, config, model, config_bytes=None):
        profile = self.root / name
        home, tmp, project = profile / "home", profile / "tmp", profile / "ROOT"
        config_dir = home / "config"
        data_dir = home / "data"
        cache_dir = home / "cache"
        for path in (home, tmp, project, config_dir, data_dir, cache_dir):
            path.mkdir(parents=True, exist_ok=True)
        config_path = project / "opencode.json"
        raw_config = config_bytes if config_bytes is not None else json.dumps(config, ensure_ascii=False).encode("utf-8")
        config_path.write_bytes(raw_config)
        expected_config_bytes = config_path.read_bytes()
        token = uuid.uuid4().hex
        self.assertGreaterEqual(len(token), 32)
        self.assertLessEqual(len(token), 128)
        binary = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        host = os.environ.get("OPENCODE_BRIDGE_HOST")
        for env_name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun),
                                ("OPENCODE_BRIDGE_HOST", host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + env_name + " is required")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(config_dir),
            "XDG_DATA_HOME": str(data_dir),
            "XDG_CACHE_HOME": str(cache_dir),
            "TMPDIR": str(tmp),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        self.process = subprocess.Popen(
            [binary, "serve", "--db", str(profile / "catalog.sqlite"), "--directory", str(project),
             "--base-url", MODEL_PROVIDER_URL, "--model", model, "--bun", bun, "--host", host, "--port", "0",
             "--tool-policy", "none", "--timeout-ms", "15000", "--max-steps", "1", "--tui-compat", "on"],
            cwd=project, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        url = self.read_ready()
        return {"url": url, "token": token, "project": project, "snapshot_deadline": time.monotonic() + 10,
                "config_path": config_path, "config_bytes": expected_config_bytes}

    def get_json(self, server, path, timeout=10, deadline=None):
        if deadline is not None:
            timeout = deadline - time.monotonic()
            self.assertGreater(timeout, 0, "snapshot window elapsed before GET")
        request = Request(server["url"] + path, headers={"Authorization": self.auth(server["token"])})
        try:
            with urlopen(request, timeout=timeout) as response:
                status = response.status
                payload = response.read()
        except HTTPError as error:
            status, payload = error.code, error.read()
        if deadline is not None:
            self.assertLessEqual(time.monotonic(), deadline, "catalog response arrived after snapshot deadline")
        return status, json.loads(payload)

    def close_server(self, server):
        self.assertIsNone(self.process.poll(), "server exited before successful close")
        deadline = time.monotonic() + 10
        body = json.dumps({"id": "close", "op": "close"}).encode("utf-8")
        request = Request(server["url"] + "/experimental/m2/command", data=body, method="POST",
                          headers={"Authorization": "Bearer " + server["token"], "Content-Type": "application/json"})
        with urlopen(request, timeout=max(0.1, deadline - time.monotonic())) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"id": "close", "ok": True, "result": None})
        self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)

    def expected_responses(self, project, dynamic=False):
        expected = copy.deepcopy(self.fixture["responses"])
        for response in expected:
            body = response["body"]
            if body.get("location", {}).get("directory") == "$ROOT":
                body["location"]["directory"] = str(project)
            if not dynamic:
                continue
            data = body["data"]
            for record in data:
                if record.get("id") == PROVIDER_ID and response["path"] == "/api/provider":
                    record["id"] = RENAMED_PROVIDER_ID
                if record.get("providerID") == PROVIDER_ID:
                    record["providerID"] = RENAMED_PROVIDER_ID
                    if record.get("id") == MODEL_ID:
                        record["id"] = RENAMED_MODEL_ID
                        record["modelID"] = RENAMED_MODEL_ID_ON_WIRE
                        record["name"] = RENAMED_MODEL_NAME
                        record["time"]["released"] = 1893456000000
                        record["cost"] = copy.deepcopy(RENAMED_COST)
            if any(record.get("id") == RENAMED_MODEL_ID for record in data):
                renamed = next(record for record in data if record.get("id") == RENAMED_MODEL_ID)
                data.remove(renamed)
                data.insert(0, renamed)
        return {response["path"]: response for response in expected}

    def json_kind(self, value):
        if value is None:
            return "null"
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, (int, float)):
            return "number"
        if isinstance(value, str):
            return "string"
        if isinstance(value, list):
            return "array"
        if isinstance(value, dict):
            return "object"
        return type(value).__name__

    def json_summary(self, value):
        if isinstance(value, dict):
            return "keys=" + repr(sorted(value))
        if isinstance(value, list):
            return "length=" + str(len(value))
        rendered = repr(value)
        return rendered if len(rendered) <= 100 else rendered[:97] + "..."

    def pointer_part(self, value):
        return str(value).replace("~", "~0").replace("/", "~1")

    def json_difference(self, expected, actual, pointer=""):
        expected_kind = self.json_kind(expected)
        actual_kind = self.json_kind(actual)
        if expected_kind != actual_kind:
            return pointer, expected, actual, "value type differs"
        if isinstance(expected, dict):
            missing = sorted(set(expected) - set(actual))
            extra = sorted(set(actual) - set(expected))
            if missing or extra:
                return pointer, expected, actual, "missing keys=" + repr(missing) + " extra keys=" + repr(extra)
            for key in sorted(expected):
                difference = self.json_difference(expected[key], actual[key], pointer + "/" + self.pointer_part(key))
                if difference is not None:
                    return difference
            return None
        if isinstance(expected, list):
            if len(expected) != len(actual):
                return pointer, expected, actual, "array length differs"
            for index, (expected_item, actual_item) in enumerate(zip(expected, actual)):
                difference = self.json_difference(expected_item, actual_item, pointer + "/" + str(index))
                if difference is not None:
                    return difference
            return None
        if expected_kind == "number":
            return None if expected == actual else (pointer, expected, actual, "numeric value differs")
        return None if expected == actual else (pointer, expected, actual, "value differs")

    def identity_for_pointer(self, path, pointer, expected_body, actual_body):
        parts = pointer.split("/")
        if len(parts) > 2 and parts[1] == "data" and parts[2].isdigit():
            index = int(parts[2])
            for body in (expected_body, actual_body):
                data = body.get("data", []) if isinstance(body, dict) else []
                if index < len(data) and isinstance(data[index], dict):
                    record = data[index]
                    if "providerID" in record:
                        return "model " + repr((record.get("providerID"), record.get("id")))
                    if "id" in record:
                        return "provider " + repr(record["id"])
        return "catalog " + path

    def assert_json_body(self, path, expected, actual):
        difference = self.json_difference(expected, actual)
        if difference is None:
            return
        pointer, expected_value, actual_value, detail = difference
        identity = self.identity_for_pointer(path, pointer, expected, actual)
        if detail.startswith("array length"):
            values = "expected=" + str(len(expected_value)) + " actual=" + str(len(actual_value))
        elif detail.startswith("missing keys"):
            values = "expected_type=object actual_type=object " + detail
        else:
            values = ("expected_type=" + self.json_kind(expected_value) + " expected=" + self.json_summary(expected_value)
                      + " actual_type=" + self.json_kind(actual_value) + " actual=" + self.json_summary(actual_value))
        self.fail("catalog mismatch path=" + path + " identity=" + identity + " JSON Pointer="
                  + (pointer or "<root>") + " " + detail + " " + values)

    def fetch_complete_snapshot(self, server, expected):
        deadline = server["snapshot_deadline"]
        last_mismatches = {}
        while time.monotonic() < deadline:
            round_results = {}
            completed = True
            for path, target in expected.items():
                if time.monotonic() >= deadline:
                    completed = False
                    break
                status, body = self.get_json(server, path, deadline=deadline)
                round_results[path] = (status, body)
            if completed and time.monotonic() <= deadline:
                last_mismatches = {}
                for path, target in expected.items():
                    status, body = round_results[path]
                    if status != target["status"]:
                        last_mismatches[path] = ("catalog mismatch path=" + path + " HTTP status expected="
                                                 + str(target["status"]) + " actual=" + str(status))
                    else:
                        try:
                            self.assert_json_body(path, target["body"], body)
                        except AssertionError as error:
                            last_mismatches[path] = str(error)
                if not last_mismatches:
                    return round_results
        if last_mismatches:
            self.fail("catalog snapshot timeout; " + next(iter(last_mismatches.values())))
        self.fail("catalog did not reach one complete fixture snapshot within 10 seconds")

    def assert_snapshot_identities(self, snapshot, expected_counts):
        providers = snapshot["/api/provider"][1]["data"]
        self.assertEqual(len(providers), expected_counts["/api/provider"])
        provider_ids = [provider["id"] for provider in providers]
        self.assertEqual(len(provider_ids), len(set(provider_ids)))
        self.assertTrue(all("models" not in provider for provider in providers))
        for path, count in expected_counts.items():
            if path == "/api/provider":
                continue
            models = snapshot[path][1]["data"]
            self.assertEqual(len(models), count)
            model_ids = [(model["providerID"], model["id"]) for model in models]
            self.assertEqual(len(model_ids), len(set(model_ids)))

    def assert_no_model_requests(self):
        with self.provider_state.lock:
            self.assertEqual(self.provider_state.requests, [], "catalog test unexpectedly sent a model request")

    def assert_config_unchanged(self, server):
        self.assertEqual(server["config_path"].read_bytes(), server["config_bytes"])

    def test_builtin_catalog_matches_complete_public_fixture(self):
        server = self.start_profile("builtin", self.fixture["config"], "fixture-default")
        try:
            expected = self.expected_responses(server["project"])
            snapshot = self.fetch_complete_snapshot(server, expected)
            self.assert_snapshot_identities(snapshot, EXPECTED_COUNTS)
            chat = snapshot["/api/model"][1]["data"]
            self.assertTrue(all(model["type"] == "chat" and model["enabled"] for model in chat))
            self.assertNotIn("chat-disabled", {model["id"] for model in chat})
            chat_models = snapshot["/api/model?types=chat"][1]["data"]
            self.assertEqual(next(model for model in chat_models if model["id"] == "chat-new")["variants"],
                             [{"id": item, "settings": {"reasoningEffort": item}} for item in ("low", "medium", "high")])
            self.assertEqual(next(model for model in chat_models if model["id"] == "chat-old")["variants"],
                             [{"id": "precise", "settings": {"temperature": 0.1},
                               "headers": {"X-Variant": "precise"}, "body": {"variant": "precise"}}])
            combined = snapshot["/api/model?types=chat&types=image&types=decision"][1]["data"]
            seen_types = list(dict.fromkeys(model["type"] for model in combined))
            self.assertEqual(seen_types, ["chat", "image", "decision"])
            self.assert_no_model_requests()
            self.close_server(server)
            self.assert_config_unchanged(server)
            self.assert_no_model_requests()
        finally:
            if self.process.poll() is None:
                self.close_server(server)

    def test_renamed_configured_provider_model_keeps_catalog_metadata(self):
        config = copy.deepcopy(self.fixture["config"])
        providers = config["providers"]
        original_provider = providers[PROVIDER_ID]
        models = original_provider["models"]
        renamed_model = models.pop(MODEL_ID)
        new_models = {RENAMED_MODEL_ID: renamed_model}
        new_models.update(models)
        original_provider["models"] = new_models
        renamed_model["modelID"] = RENAMED_MODEL_ID_ON_WIRE
        renamed_model["name"] = RENAMED_MODEL_NAME
        renamed_model["releaseDate"] = "2030-01-01"
        renamed_model["cost"] = copy.deepcopy(RENAMED_COST_INPUT)
        config["providers"] = {
            (RENAMED_PROVIDER_ID if key == PROVIDER_ID else key): value for key, value in providers.items()
        }
        server = self.start_profile("renamed", config, "fixture-default")
        try:
            expected = self.expected_responses(server["project"], dynamic=True)
            snapshot = self.fetch_complete_snapshot(server, expected)
            self.assert_snapshot_identities(snapshot, EXPECTED_COUNTS)
            provider_data = snapshot["/api/provider"][1]["data"]
            self.assertNotIn(PROVIDER_ID, {provider["id"] for provider in provider_data})
            self.assertIn(RENAMED_PROVIDER_ID, {provider["id"] for provider in provider_data})
            for path in ("/api/model", "/api/model?types=chat", "/api/model?types=chat&types=image&types=decision",
                         "/api/model?types=chat&types=chat"):
                data = snapshot[path][1]["data"]
                self.assertEqual(data[0]["providerID"], RENAMED_PROVIDER_ID)
                self.assertEqual(data[0]["id"], RENAMED_MODEL_ID)
                self.assertNotIn((PROVIDER_ID, MODEL_ID), {(model["providerID"], model["id"]) for model in data})
            renamed = next(model for model in snapshot["/api/model?types=chat"][1]["data"]
                           if model["providerID"] == RENAMED_PROVIDER_ID and model["id"] == RENAMED_MODEL_ID)
            self.assertEqual(renamed["modelID"], RENAMED_MODEL_ID_ON_WIRE)
            self.assertEqual(renamed["name"], RENAMED_MODEL_NAME)
            self.assertEqual(renamed["time"]["released"], 1893456000000)
            self.assertEqual(renamed["cost"], RENAMED_COST)
            self.assertEqual(renamed["variants"], [{"id": item, "settings": {"reasoningEffort": item}}
                                                    for item in ("low", "medium", "high")])
            self.assert_no_model_requests()
            self.close_server(server)
            self.assert_config_unchanged(server)
            self.assert_no_model_requests()
        finally:
            if self.process.poll() is None:
                self.close_server(server)

    def test_explicit_technical_model_without_provider_config(self):
        server = self.start_profile("technical", {}, "fixture", config_bytes=b"{}")
        expected_model = [{
            "id": "fixture", "modelID": "fixture", "providerID": "rust", "name": "fixture (experimental text-only)",
            "capabilities": {"tools": False, "input": ["text"], "output": ["text"]}, "variants": [],
            "time": {"released": 0}, "cost": [], "status": "alpha", "enabled": True,
            "limit": {"context": 65536, "output": 256},
        }]
        expected_provider = [{
            "id": "rust", "name": "Experimental native text-only", "activation": "enabled", "package": "rust",
        }]
        try:
            for path, expected_data in (("/api/model", expected_model), ("/api/provider", expected_provider)):
                status, body = self.get_json(server, path)
                self.assertEqual(status, 200)
                self.assertEqual(body["location"]["directory"], str(server["project"]))
                self.assertEqual(body["data"], expected_data)
            self.assert_no_model_requests()
            self.close_server(server)
            self.assert_config_unchanged(server)
            self.assert_no_model_requests()
        finally:
            if self.process.poll() is None:
                self.close_server(server)


if __name__ == "__main__":
    unittest.main()
