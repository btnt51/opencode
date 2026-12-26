import base64
import http.server
import json
import os
import pathlib
import random
import re
import string
import subprocess
import tempfile
import threading
import time
import unittest
import queue
import urllib.error
import urllib.request


def required_path(name):
    value = os.environ.get(name)
    if not value or not pathlib.Path(value).is_absolute():
        raise RuntimeError(f"{name} must be set to an absolute path")
    return value


class ProviderHandler(http.server.BaseHTTPRequestHandler):
    requests_seen = 0

    def do_POST(self):
        type(self).requests_seen += 1
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"choices":[]}')

    def log_message(self, _format, *_args):
        pass


class NativeServer:
    def __init__(self, owner, profile="none", config=None, locations=None):
        binaries = {name: required_path(name) for name in (
            "OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST", "OPENCODE_NATIVE_BIN")}
        self.temp = tempfile.TemporaryDirectory(prefix="ocn02-")
        self.root = pathlib.Path(self.temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.instructions = self.root / "empty-instructions"
        self.instructions.mkdir()
        self.config_dir = self.root / "config"
        self.config_dir.mkdir()
        self.home = self.root / "home"
        self.home.mkdir()
        self.xdg = self.root / "xdg"
        self.xdg.mkdir()
        self.db = self.root / "state.sqlite"
        self.token = "".join(random.SystemRandom().choices(string.ascii_letters + string.digits, k=40))

        self.provider_handler = type("TestProviderHandler", (ProviderHandler,), {"requests_seen": 0})
        self.provider = http.server.ThreadingHTTPServer(("127.0.0.1", 0), self.provider_handler)
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.provider_url = f"http://127.0.0.1:{self.provider.server_port}/v1"

        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.xdg / "config"),
            "XDG_DATA_HOME": str(self.xdg / "data"),
            "XDG_CACHE_HOME": str(self.xdg / "cache"),
            "XDG_STATE_HOME": str(self.xdg / "state"),
            **binaries,
            "OPENCODE_DISABLE_FREE_MODELS": "1",
            "OPENCODE_RUST_HTTP_TOKEN": self.token,
        }
        config_path = self.project / "opencode.json"
        if config is not None:
            config_json = json.dumps(config).replace("$PROVIDER_URL", self.provider_url)
            config_path.write_text(config_json, encoding="utf-8")
        command = [
            env["OPENCODE_RUST_BIN"], "serve", "--port", "0", "--db", str(self.db),
            "--directory", str(self.project), "--base-url", self.provider_url,
            "--model", "fixture", "--bun", env["OPENCODE_BUN"], "--host", env["OPENCODE_BRIDGE_HOST"],
            "--tui-compat", "on", "--model-route", "openai-chat",
            "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(self.instructions), "--tool-policy", profile,
            "--max-steps", "4",
        ]
        if locations is not None:
            locations_path = self.root / "locations.json"
            locations = json.loads(json.dumps(locations).replace("$PROJECT", str(self.project)))
            locations_path.write_text(json.dumps(locations), encoding="utf-8")
            command.extend(["--locations-config", str(locations_path)])
        try:
            self.process = subprocess.Popen(command, cwd=self.project, env=env, stdout=subprocess.PIPE,
                                            stderr=subprocess.DEVNULL, text=True, bufsize=1)
        except Exception:
            self.close()
            raise
        self.base_url = None
        self.stdout_lines = queue.Queue()
        self.stdout_thread = threading.Thread(target=self._read_stdout, daemon=True)
        self.stdout_thread.start()
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                self.close()
                raise RuntimeError("server exited before public ready event")
            try:
                line = self.stdout_lines.get(timeout=min(0.1, deadline - time.monotonic()))
            except queue.Empty:
                continue
            if line is None:
                self.close()
                raise RuntimeError("server stdout closed before public ready event")
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("event") == "ready" and isinstance(record.get("url"), str):
                self.base_url = record["url"].rstrip("/")
                break
        if self.base_url is None:
            self.close()
            raise RuntimeError("server readiness deadline expired")

    def _read_stdout(self):
        for line in self.process.stdout:
            self.stdout_lines.put(line)
        self.stdout_lines.put(None)

    def request(self, method, path, body=None, authenticated=True, timeout=15):
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if authenticated:
            raw = f"opencode:{self.token}".encode()
            headers["Authorization"] = "Basic " + base64.b64encode(raw).decode()
        req = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                raw = response.read()
                return response.status, raw
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def json(self, method, path, body=None, authenticated=True):
        status, raw = self.request(method, path, body, authenticated)
        return status, json.loads(raw) if raw else {}

    def close(self):
        if getattr(self, "process", None) and self.process.poll() is None:
            try:
                if self.base_url is None:
                    raise RuntimeError("server did not become ready")
                req = urllib.request.Request(
                    self.base_url + "/experimental/m2/command",
                    data=json.dumps({"id": "close", "op": "close"}).encode(),
                    headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.token},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=3):
                    pass
            except Exception:
                self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        if getattr(self, "process", None) and self.process.stdout:
            self.process.stdout.close()
        if getattr(self, "stdout_thread", None):
            self.stdout_thread.join(timeout=3)
        if getattr(self, "provider", None):
            self.provider.shutdown()
            self.provider.server_close()
            self.provider_thread.join(timeout=3)
        if getattr(self, "temp", None):
            self.temp.cleanup()


class NativeClientCapabilities(unittest.TestCase):
    def server(self, **kwargs):
        instance = NativeServer(self, **kwargs)
        self.addCleanup(instance.close)
        return instance

    def test_identity_auth_events_and_session_version(self):
        server = self.server()
        version_result = subprocess.run([required_path("OPENCODE_RUST_BIN"), "--version"],
                                        check=True, capture_output=True, text=True, timeout=15)
        version = re.sub(r"^opencode-rust ", "", version_result.stdout.strip())
        status, info = server.json("GET", "/api/info")
        self.assertEqual(status, 200)
        self.assertEqual(info["version"], version)
        self.assertIsInstance(info["pid"], int)
        self.assertIn(server.base_url, info["urls"])
        self.assertEqual(info["pid"], server.process.pid)
        self.assertTrue(info["paths"]["tmp"])

        for path in ("/api/info", "/api/model", "/api/model/default", "/api/provider",
                     "/api/provider/rust", "/api/agent", "/api/plugin"):
            status, _ = server.request("GET", path, authenticated=False)
            self.assertEqual(status, 401, path)

        event_req = urllib.request.Request(server.base_url + "/api/event", headers={
            "Authorization": "Basic " + base64.b64encode(f"opencode:{server.token}".encode()).decode()
        })
        with urllib.request.urlopen(event_req, timeout=15) as events:
            self.assertEqual(events.status, 200)

            def next_event():
                payload = []
                deadline = time.monotonic() + 90
                while True:
                    if time.monotonic() >= deadline:
                        self.fail("event stream deadline expired")
                    raw_line = events.readline()
                    if not raw_line:
                        self.fail("event stream closed before the expected event")
                    line = raw_line.decode(errors="replace").strip()
                    if not line and not payload:
                        continue
                    if line.startswith("data:"):
                        payload.append(line[5:].strip())
                    if not line and payload:
                        return json.loads("\n".join(payload))

            connected = next_event()
            self.assertEqual(connected["type"], "server.connected")
            status, created = server.json("POST", "/api/session", {"location": {"directory": str(server.project)}})
            self.assertEqual(status, 200)
            self.assertIsInstance(created["data"]["id"], str)
            while True:
                event = next_event()
                if event["type"] == "session.created":
                    break
            self.assertEqual(event["data"]["sessionID"], created["data"]["id"])
            self.assertEqual(event["data"]["version"], info["version"])

    def test_none_and_read_profiles_publish_matching_model_metadata(self):
        version_result = subprocess.run([required_path("OPENCODE_RUST_BIN"), "--version"],
                                        check=True, capture_output=True, text=True, timeout=15)
        version = re.sub(r"^opencode-rust ", "", version_result.stdout.strip())
        for policy, expected_tools in (("none", False), ("read", True)):
            with self.subTest(policy=policy):
                server = NativeServer(self, profile=policy)
                try:
                    _, info = server.json("GET", "/api/info")
                    self.assertEqual(info["version"], version)
                    self.assertEqual(info["pid"], server.process.pid)
                    self.assertIn(server.base_url, info["urls"])
                    _, models = server.json("GET", "/api/model")
                    _, default = server.json("GET", "/api/model/default")
                    self.assertEqual(len(models["data"]), 1)
                    model = models["data"][0]
                    self.assertEqual(model["providerID"], "rust")
                    self.assertEqual(model["id"], "fixture")
                    self.assertEqual(model["capabilities"]["input"], ["text"])
                    self.assertEqual(model["capabilities"]["output"], ["text"])
                    self.assertEqual(model["capabilities"]["tools"], expected_tools)
                    self.assertEqual(default["data"], model)
                    _, providers = server.json("GET", "/api/provider")
                    listed_provider = next(item for item in providers["data"] if item["id"] == "rust")
                    _, provider = server.json("GET", "/api/provider/rust")
                    self.assertEqual(provider["data"], listed_provider)
                    _, agents = server.json("GET", "/api/agent")
                    rust = next(item for item in agents["data"] if item.get("id") == "rust")
                    if policy == "read":
                        for item in (model, listed_provider, provider["data"]):
                            self.assertTrue(item.get("name"))
                            self.assertNotIn("text-only", item["name"].lower())
                        self.assertTrue(rust.get("description"))
                        self.assertNotIn("text-only", rust["description"].lower())
                finally:
                    server.close()

    def test_catalog_type_filters_and_custom_provider_catalog(self):
        server = NativeServer(self)
        try:
            _, all_models = server.json("GET", "/api/model")
            _, chat_models = server.json("GET", "/api/model?types=chat")
            _, image_models = server.json("GET", "/api/model?types=image")
            _, mixed_models = server.json("GET", "/api/model?types=image&types=chat")
            self.assertEqual(len(all_models["data"]), 1)
            self.assertEqual(len(chat_models["data"]), 1)
            self.assertEqual(image_models["data"], [])
            self.assertEqual(len(mixed_models["data"]), 1)
            self.assertEqual(server.provider_handler.requests_seen, 0)
        finally:
            server.close()

        provider = {"providers": {"ocn": {
            "package": "@opencode/ai/providers/openai/chat",
            "settings": {"baseURL": "$PROVIDER_URL"},
            "models": {},
        }}}
        empty = NativeServer(self, config=provider)
        try:
            status, listing = empty.json("GET", "/api/model")
            self.assertEqual(status, 200)
            self.assertEqual(listing["data"], [])
            status, default = empty.json("GET", "/api/model/default")
            self.assertEqual(status, 200)
            self.assertIn("location", default)
            self.assertNotIn("data", default)
            self.assertEqual(empty.provider_handler.requests_seen, 0)
        finally:
            empty.close()

        provider["providers"]["ocn"]["models"] = {
            "alternate": {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]}},
            "local": {"capabilities": {"tools": True, "input": ["text", "image"], "output": ["text"]}},
        }
        selected_differs_from_first = False
        for selected_id in ("local", "alternate"):
            with self.subTest(selected_model=selected_id):
                provider["model"] = f"ocn/{selected_id}"
                configured = NativeServer(self, config=provider)
                try:
                    _, listing = configured.json("GET", "/api/model")
                    self.assertEqual({item["id"] for item in listing["data"]}, {"local", "alternate"})
                    models = {item["id"]: item for item in listing["data"]}
                    self.assertEqual(models["alternate"]["capabilities"], {
                        "tools": False, "input": ["text"], "output": ["text"]})
                    self.assertEqual(models["local"]["capabilities"], {
                        "tools": True, "input": ["text", "image"], "output": ["text"]})
                    _, default = configured.json("GET", "/api/model/default")
                    self.assertEqual(default["data"], models[selected_id])
                    self.assertEqual(default["data"]["providerID"], "ocn")
                    self.assertNotIn("rust", [item["providerID"] for item in listing["data"]])
                    selected_differs_from_first = selected_differs_from_first or default["data"] != listing["data"][0]
                    self.assertEqual(configured.provider_handler.requests_seen, 0)
                finally:
                    configured.close()
        self.assertTrue(selected_differs_from_first)

    def test_location_overrides_model_and_policy_in_both_directions(self):
        location = {"version": 1, "locations": [{"directory": "$PROJECT",
                    "toolPolicy": "read", "modelRoute": "openai-chat", "model": "fixture-read"}]}
        server = self.server(profile="none", locations=location)
        status, models = server.json("GET", "/api/model")
        self.assertEqual(status, 200)
        self.assertEqual(models["data"][0]["id"], "fixture-read")
        self.assertTrue(models["data"][0]["capabilities"]["tools"])

        reverse = {"version": 1, "locations": [{"directory": "$PROJECT",
                   "toolPolicy": "none", "modelRoute": "openai-chat", "model": "fixture"}]}
        server = self.server(profile="read", locations=reverse)
        _, models = server.json("GET", "/api/model")
        self.assertEqual(models["data"][0]["id"], "fixture")
        self.assertFalse(models["data"][0]["capabilities"]["tools"])

    def test_builtin_plugin_becomes_active_without_internal_records(self):
        server = self.server()
        deadline = time.monotonic() + 90
        plugins = []
        while time.monotonic() < deadline:
            status, body = server.json("GET", "/api/plugin")
            self.assertEqual(status, 200)
            plugins = body["data"]
            if any(item.get("id") == "opencode.skill" and
                   item.get("source", {}).get("type") == "builtin" and
                   item.get("state", {}).get("status") == "active" for item in plugins):
                break
            time.sleep(0.2)
        builtin = next(item for item in plugins if item.get("id") == "opencode.skill")
        self.assertEqual(builtin["source"]["type"], "builtin")
        self.assertEqual(builtin["state"]["status"], "active")
        self.assertIn("features", builtin)
        for item in plugins:
            self.assertIn("source", item)
            self.assertIn("features", item)
            self.assertIn("state", item)
            self.assertFalse(str(item.get("id", "")).startswith("opencode.bridge."))
        self.assertFalse(any(item.get("id") == "plugin.ready" for item in plugins))


if __name__ == "__main__":
    unittest.main()
