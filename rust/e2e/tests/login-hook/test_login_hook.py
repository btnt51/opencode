"""Black-box HTTP coverage for the Effect OAuth login hook contract."""

import base64
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


FIXTURE_NAME = "login_plugin.ts"
ACCESS_SECRET = "fixture-access-secret"
REFRESH_SECRET = "fixture-refresh-secret"
TOKEN = "A" * 32


class LoginHookTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="login-hook-")
        self.addCleanup(self.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.database = self.root / "db.sqlite"
        self.config_dir = self.root / "config"
        self.config_dir.mkdir()
        self.config_snapshot = {}
        self.fixture_source = Path(__file__).with_name(FIXTURE_NAME)
        self.fixture_source_bytes = self.fixture_source.read_bytes()
        self.fixture_copy = self.root / FIXTURE_NAME
        shutil.copyfile(self.fixture_source, self.fixture_copy)
        self.fixture_bytes = self.fixture_copy.read_bytes()

        required = ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST", "OPENCODE_TEST_PLUGIN_ROOT", "OPENCODE_TEST_EFFECT_ROOT")
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            self.fail("missing test operation variables: " + ", ".join(missing))

        modules = self.root / "node_modules"
        (modules / "@opencode").mkdir(parents=True)
        (modules / "@opencode" / "plugin").symlink_to(Path(os.environ["OPENCODE_TEST_PLUGIN_ROOT"]).resolve(), target_is_directory=True)
        (modules / "effect").symlink_to(Path(os.environ["OPENCODE_TEST_EFFECT_ROOT"]).resolve(), target_is_directory=True)
        self.env = os.environ.copy()
        self.env["OPENCODE_CONFIG_DIR"] = str(self.config_dir)
        self.env["OPENCODE_RUST_HTTP_TOKEN"] = TOKEN
        self.env.pop("OPENCODE_CONFIG", None)
        self.env.pop("OPENCODE_CONFIG_CONTENT", None)
        self.log_out = (self.root / "stdout.log").open("wb")
        self.log_err = (self.root / "stderr.log").open("wb")
        self.process = None
        self.url = None

    def cleanup(self):
        try:
            process = getattr(self, "process", None)
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            for handle_name in ("log_out", "log_err"):
                handle = getattr(self, handle_name, None)
                if handle and not handle.closed:
                    handle.close()
            if hasattr(self, "fixture_copy") and self.fixture_copy.exists():
                if self.fixture_copy.read_bytes() != self.fixture_bytes:
                    raise AssertionError("temporary plugin fixture changed")
            if hasattr(self, "fixture_source_bytes") and self.fixture_source.read_bytes() != self.fixture_source_bytes:
                raise AssertionError("test plugin fixture changed")
            if hasattr(self, "config_snapshot"):
                current = {path: path.read_bytes() for path in self.config_dir.rglob("*") if path.is_file()}
                if current != self.config_snapshot:
                    raise AssertionError("configuration files changed")
            for filename in ("stdout.log", "stderr.log"):
                path = self.root / filename
                if path.exists() and any(secret.encode("ascii") in path.read_bytes() for secret in (ACCESS_SECRET, REFRESH_SECRET)):
                    raise AssertionError("synthetic credential appeared in process output")
        finally:
            temp = getattr(self, "temp", None)
            if temp:
                temp.cleanup()

    def start(self, deny=False):
        self.fixture_copy = self.root / FIXTURE_NAME
        args = [
            os.environ["OPENCODE_RUST_BIN"], "serve",
            "--db", str(self.database),
            "--directory", str(self.project),
            "--base-url", "http://127.0.0.1:19099/v1",
            "--model", "fixture",
            "--bun", os.environ["OPENCODE_BUN"],
            "--host", os.environ["OPENCODE_BRIDGE_HOST"],
            "--port", "0",
            "--tool-policy", "none",
            "--timeout-ms", "15000",
            "--max-steps", "1",
            "--tui-compat", "on",
            "--plugin-mode", "effect",
            "--plugin", str(self.fixture_copy),
        ]
        if deny:
            self.env["OPENCODE_CONFIG_CONTENT"] = json.dumps({"policies": [{
                "action": "integration.connect", "resource": "fixture-login", "effect": "deny",
            }]})
        self.config_snapshot = {path: path.read_bytes() for path in self.config_dir.rglob("*") if path.is_file()}
        self.process = subprocess.Popen(
            args, cwd=self.root, env=self.env, stdin=subprocess.DEVNULL,
            stdout=self.log_out, stderr=self.log_err,
        )
        deadline = time.monotonic() + 70
        # The process output goes directly to a private file; poll it without exposing its contents.
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                self.fail("service exited before ready")
            content = (self.root / "stdout.log").read_bytes()
            for line in content.splitlines():
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if event.get("event") == "ready" and event.get("url"):
                    candidate = event["url"].rstrip("/")
                    if urllib.parse.urlparse(candidate).hostname not in ("127.0.0.1", "localhost", "::1"):
                        self.fail("service ready URL is not loopback")
                    self.url = candidate
                    return
            time.sleep(0.1)
        self.fail("service did not emit ready within 70 seconds")

    def request(self, method, path, body=None, expected_status=200, return_status=False):
        credentials = base64.b64encode(("opencode:" + TOKEN).encode("utf-8")).decode("ascii")
        headers = {"Authorization": "Basic " + credentials}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.url + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                raw = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            status = error.code
            raw = error.read()
            error.close()
        allowed_statuses = expected_status if isinstance(expected_status, tuple) else (expected_status,)
        if status not in allowed_statuses:
            self.fail("unexpected HTTP status")
        if expected_status == 204:
            if raw != b"":
                self.fail("204 response body is not empty")
            return None
        if any(secret.encode("ascii") in raw for secret in (ACCESS_SECRET, REFRESH_SECRET)):
            self.fail("synthetic credential appeared in HTTP response")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            self.fail("response was not valid JSON")
        if return_status:
            return status, payload
        return payload

    def wait_for_integration(self):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status, result = self.request(
                "GET", "/api/integration/fixture-login", expected_status=(200, 404), return_status=True,
            )
            if status == 404:
                self.assertEqual(result, {
                    "_tag": "IntegrationNotFoundError",
                    "integrationID": "fixture-login",
                    "message": "Integration not found: fixture-login",
                })
                time.sleep(0.1)
                continue
            self.assertIsInstance(result.get("location"), dict)
            data = result.get("data")
            methods = data.get("methods", []) if isinstance(data, dict) else []
            if any(method.get("id") == "fixture-code" for method in methods):
                self.assertEqual(data["id"], "fixture-login")
                self.assertEqual(data["name"], "Fixture Login")
                self.assertEqual(data["connections"], [])
                return data
            time.sleep(0.1)
        self.fail("fixture-login method was not registered within 10 seconds")

    def test_oauth_code_login_and_event_lifecycle(self):
        self.start()
        integration = self.wait_for_integration()
        self.assertEqual(integration["id"], "fixture-login")
        self.assertEqual(integration["name"], "Fixture Login")
        self.assertEqual(integration["connections"], [])
        method = next(item for item in integration["methods"] if item.get("id") == "fixture-code")
        self.assertEqual({key: method.get(key) for key in ("id", "type", "label")}, {
            "id": "fixture-code", "type": "oauth", "label": "Fixture Code",
        })
        listing = self.request("GET", "/api/integration")
        self.assertIsInstance(listing.get("location"), dict)
        self.assertIn("fixture-login", [item.get("id") for item in listing.get("data", [])])

        started = self.request("POST", "/api/integration/fixture-login/connect/oauth", {
            "methodID": "fixture-code", "label": "Fixture Account",
        })
        attempt = started["data"]
        self.assertTrue(attempt["attemptID"])
        self.assertEqual(attempt["mode"], "code")
        self.assertEqual(attempt["url"], "https://fixture.invalid/authorize")
        self.assertEqual(attempt["instructions"], "Enter fixture-code")
        self.assertEqual(attempt["time"]["expires"] - attempt["time"]["created"], 600000)
        attempt_path = "/api/integration/fixture-login/connect/oauth/" + attempt["attemptID"]
        pending = self.request("GET", attempt_path)["data"]
        self.assertEqual(pending["status"], "pending")
        self.assertEqual(self.request("GET", "/api/integration/fixture-login")["data"]["connections"], [])

        self.request("POST", attempt_path + "/complete", {"code": "fixture-code"}, expected_status=204)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            completed = self.request("GET", attempt_path)["data"]
            if completed.get("status") == "complete":
                break
            time.sleep(0.1)
        self.assertEqual(completed["status"], "complete")
        self.assertEqual(completed["time"], pending["time"])
        integration = self.request("GET", "/api/integration/fixture-login")["data"]
        self.assertEqual(len(integration["connections"]), 1)
        connection = integration["connections"][0]
        self.assertEqual(connection["type"], "credential")
        self.assertTrue(connection["id"])
        self.assertEqual(connection["label"], "Fixture Account")
        self.assertEqual(connection["method"], "oauth")

        event_path = self.project / "login-events.jsonl"
        event_deadline = time.monotonic() + 5
        events = []
        while time.monotonic() < event_deadline:
            if event_path.exists():
                try:
                    events = [json.loads(line) for line in event_path.read_text(encoding="utf-8").splitlines()]
                except json.JSONDecodeError:
                    events = []
                if len(events) == 3:
                    break
            time.sleep(0.05)
        self.assertEqual(events, [
            {"event": "authorize"},
            {"event": "callback", "code": "fixture-code"},
            {"event": "attempt.closed"},
        ])

    def test_deny_policy_hides_integration_and_blocks_connect(self):
        self.start(deny=True)
        integration = self.wait_for_integration()
        method = next(item for item in integration["methods"] if item.get("id") == "fixture-code")
        self.assertEqual({key: method.get(key) for key in ("id", "type", "label")}, {
            "id": "fixture-code", "type": "oauth", "label": "Fixture Code",
        })
        listing = self.request("GET", "/api/integration")
        self.assertNotIn("fixture-login", [item.get("id") for item in listing.get("data", [])])
        response = self.request("POST", "/api/integration/fixture-login/connect/oauth", {
            "methodID": "fixture-code", "label": "Fixture Account",
        }, expected_status=400)
        self.assertEqual(response.get("kind"), "integration_policy")
        self.assertEqual(response.get("message"), "Blocked by configuration policy: connecting fixture-login is not allowed")
        self.assertEqual(self.request("GET", "/api/integration/fixture-login")["data"]["connections"], [])
        event_path = self.project / "login-events.jsonl"
        self.assertFalse(event_path.exists() and event_path.read_text(encoding="utf-8").strip())
