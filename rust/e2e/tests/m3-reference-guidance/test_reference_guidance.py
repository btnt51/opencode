"""Black-box reference guidance checks against public HTTP and model requests."""

import base64
import importlib.util
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
RUST_DIR = HERE.parents[2]
WORKTREE = RUST_DIR.parent
TUI_HELPER = RUST_DIR / "e2e" / "test_tui_mvp.py"
SPEC = importlib.util.spec_from_file_location("m3_reference_tui_helper", TUI_HELPER)
TUI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TUI)
NATIVE_HELPER = RUST_DIR / "e2e" / "test_native_instructions.py"
NATIVE_SPEC = importlib.util.spec_from_file_location("m3_reference_native_helper", NATIVE_HELPER)
NATIVE = importlib.util.module_from_spec(NATIVE_SPEC)
NATIVE_SPEC.loader.exec_module(NATIVE)
TOKEN = TUI.TOKEN
INTRO = "Project references provide additional directories that can be accessed when relevant."


class ReferenceApp:
    def __init__(self, root, instructions="v2", description=True):
        self.root = Path(root)
        self.project = self.root / "project"
        self.directory = self.project / "sub" / "work"
        self.directory.mkdir(parents=True, exist_ok=True)
        (self.project / "reference-docs").mkdir(exist_ok=True)
        (self.root / "home").mkdir(exist_ok=True)
        if not (self.project / ".git").exists():
            subprocess.run(
                ["git", "init", "--quiet", str(self.project)], cwd=self.root,
                env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.root / "home")},
                check=True, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        if not (self.project / "opencode.json").exists():
            reference = {"path": "./sub/../reference-docs"}
            if description:
                reference["description"] = "Use for product documentation"
            (self.project / "opencode.json").write_text(json.dumps({"references": {"docs": reference}}), encoding="utf-8")
        self.config = self.root / "config"
        self.config.mkdir(exist_ok=True)
        self.db = self.root / "state.db"
        self.provider = TUI.Provider()
        self.closed = False
        self.process = None
        try:
            env = os.environ.copy()
            env.update({
                "OPENCODE_RUST_HTTP_TOKEN": TOKEN,
                "OPENCODE_TEST_HOME": str(self.root / "home"),
                "XDG_CONFIG_HOME": str(self.root / "config"),
                "XDG_DATA_HOME": str(self.root / "data"),
                "XDG_STATE_HOME": str(self.root / "state"),
            })
            env.pop("OPENROUTER_API_KEY", None)
            command = [
                os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(self.db),
                "--directory", str(self.directory), "--base-url", self.provider.url,
                "--model", TUI.MODEL, "--bun", os.environ["OPENCODE_BUN"],
                "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0",
                "--timeout-ms", "15000", "--max-steps", "1", "--tool-policy", "none",
                "--tui-compat", "on", "--step-accounting", "logical",
            ]
            if instructions is not None:
                command.extend(["--instructions", instructions])
            if instructions == "v2":
                command.extend(["--instruction-config", str(self.config)])
            self.process = subprocess.Popen(command, cwd=RUST_DIR, env=env,
                                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                            text=True, start_new_session=True)
            self.base = self._ready()
        except BaseException:
            if self.process is not None:
                try:
                    self._stop_process()
                except BaseException:
                    pass
            try:
                self.provider.close()
            except BaseException:
                pass
            raise

    def _ready(self):
        import selectors

        selector = selectors.DefaultSelector()
        selector.register(self.process.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + 30
        try:
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    raise AssertionError("public server exited before readiness")
                if selector.select(0.2):
                    line = self.process.stdout.readline()
                    if line:
                        record = json.loads(line)
                        if record.get("event") == "ready" and record.get("url", "").startswith("http://127.0.0.1:"):
                            return record["url"].rstrip("/")
            raise AssertionError("public server did not become ready")
        finally:
            selector.close()

    def call(self, method, path, body=None):
        headers = {"Authorization": "Basic " + base64.b64encode(("opencode:" + TOKEN).encode()).decode()}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self.base + path, data=None if body is None else json.dumps(body).encode(),
                          headers=headers, method=method)
        try:
            with urlopen(request, timeout=5) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    def stop(self):
        if self.process.poll() is None:
            try:
                request = Request(self.base + "/experimental/m2/command",
                                  data=json.dumps({"id": "close", "op": "close"}).encode(),
                                  headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
                with urlopen(request, timeout=2):
                    pass
                self.process.wait(timeout=3)
            except Exception:
                self._stop_process()
        if self.process.stdout is not None and not self.process.stdout.closed:
            self.process.stdout.close()

    def _stop_process(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        if self.process is not None and self.process.stdout is not None and not self.process.stdout.closed:
            self.process.stdout.close()

    def close(self):
        if not self.closed:
            self.closed = True
            self.stop()
            self.provider.close()


class M3ReferenceGuidance(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-reference-guidance-")
        self.addCleanup(self.temp.cleanup)
        self.app = ReferenceApp(Path(self.temp.name))
        self.addCleanup(self.app.close)

    def witness(self):
        path = Path(os.environ["OPENCODE_M3_REFERENCE_WITNESS"])
        self.assertTrue(path.is_absolute() and path.is_file(), "public reference witness is unavailable")
        record = json.loads(path.read_text(encoding="utf-8"))
        self.assertIn("version", record)
        return record

    def list_via_public_client(self):
        env = os.environ.copy()
        env.update({
            "OPENCODE_M3_CLIENT_ENTRY": os.environ["OPENCODE_M3_CLIENT_ENTRY"],
            "OPENCODE_M3_BASE_URL": self.app.base,
            "OPENCODE_M3_PROJECT_DIRECTORY": str(self.app.directory),
            "OPENCODE_M3_BASIC_TOKEN": TOKEN,
        })
        result = subprocess.run(
            [os.environ["OPENCODE_BUN"], "run", str(HERE / "client-reference-driver.ts")],
            cwd=WORKTREE, env=env, capture_output=True, text=True, timeout=25, check=False,
        )
        self.assertEqual(result.returncode, 0, "public Promise client reference.list failed")
        try:
            return json.loads(result.stdout.strip().splitlines()[-1])
        except (IndexError, ValueError):
            self.fail("public Promise client returned no result record")

    def native_agent(self, instructions="v2", legacy=False, root=None, provider=None):
        provider = provider or NATIVE.NativeGateProvider()
        profile = Path(root) if root is not None else Path(self.temp.name) / "native-profile"
        agent = NATIVE.NativeAgent(
            provider,
            profile,
            instructions=instructions,
            legacy=legacy,
            directory=self.app.directory,
            instruction_config=self.app.config,
            test_home=Path(self.temp.name) / "native-home",
            project=self.app.project,
        )
        return provider, agent

    def primary(self, agent, provider, session_id, item_id, prompt):
        request_number = len(provider.requests) + 1
        admitted = agent.command("session.prompt", sessionID=session_id, itemID=item_id, text=prompt, resume=True)
        self.assertTrue(admitted["ok"])
        observed = provider.wait_request(request_number, timeout=60)
        body = json.loads(observed["body"])
        self.assertTrue(any(
            message.get("role") == "user" and wire_content_matches(message.get("content"), prompt)
            for message in body.get("messages", [])
        ), "first model request after prompt did not contain that exact user input")
        idle = agent.command("session.awaitIdle", sessionID=session_id)
        self.assertTrue(idle["ok"])
        return body

    def state_receipt(self, profile, session_id):
        result = subprocess.run(
            ["python3", os.environ["OPENCODE_M3_REFERENCE_STATE"], str(Path(profile).resolve()), session_id],
            capture_output=True, text=True, timeout=25, check=False,
        )
        self.assertEqual(result.returncode, 0, "public stored-state receipt failed")
        try:
            receipt = json.loads(result.stdout)
        except ValueError:
            self.fail("public stored-state receipt was not valid JSON")
        for key in ("history_sha256", "blobs_sha256", "epoch_sha256"):
            self.assertIsInstance(receipt.get(key), str)
        return receipt

    def test_temporary_server_failure_closes_owned_resources(self):
        provider = TUI.Provider()
        root = Path(self.temp.name) / "failed-launch-profile"
        with patch.object(TUI, "Provider", return_value=provider), patch.dict(os.environ, {"OPENCODE_RUST_BIN": "/bin/false"}):
            with self.assertRaisesRegex(AssertionError, "server exited before readiness"):
                ReferenceApp(root)
        with self.assertRaises(URLError) as raised:
            urlopen(provider.url, timeout=1)
        self.assertIsInstance(raised.exception.reason, ConnectionRefusedError)

    def test_reference_list_and_primary_request_use_complete_guidance(self):
        witness = self.witness()
        expected_path = str((self.app.project / witness["relative_path"]).resolve())
        query = urlencode({"location[directory]": str(self.app.directory)})
        status, response = self.app.call("GET", "/api/reference?" + query)
        self.assertEqual(status, 200)
        reference = next(item for item in response["data"] if item["name"] == "docs")
        self.assertEqual(reference["path"], expected_path)
        self.assertEqual(reference["description"], witness["description"])
        self.assertEqual(reference["source"], {"type": "local", "path": expected_path})
        self.assertNotIn("description", reference["source"])

        client_result = self.list_via_public_client()
        self.assertEqual(client_result["location"]["directory"], str(self.app.directory))
        self.assertEqual(next(item for item in client_result["data"] if item["name"] == reference["name"]), reference)

        provider, agent = self.native_agent()
        prompt = "reference guidance primary request"
        try:
            session_id = "ses_m3_reference_primary"
            created = agent.command("session.create", sessionID=session_id)
            self.assertTrue(created["ok"])
            body = self.primary(agent, provider, session_id, "item_m3_reference_primary", prompt)
            system_contents = list(NATIVE.chat_message_contents(body, "system"))
            full_block = witness["template"].replace("{path}", expected_path)
            matching = [content for content in system_contents if INTRO in content]
            self.assertEqual(len(matching), 1)
            primary = matching[0]
            self.assertIn(full_block, primary)
            for section in ("available_skills", "Instructions from:", "Here is some useful information"):
                if section in primary:
                    self.assertLess(primary.index(full_block), primary.index(section))
        finally:
            agent.close()
            provider.close()

    def test_reference_without_description_is_listed_without_guidance(self):
        self.app.close()
        self.app = ReferenceApp(Path(self.temp.name) / "no-description-profile", description=False)
        self.addCleanup(self.app.close)
        witness = self.witness()
        query = urlencode({"location[directory]": str(self.app.directory)})
        status, response = self.app.call("GET", "/api/reference?" + query)
        self.assertEqual(status, 200)
        reference = next(item for item in response["data"] if item["name"] == "docs")
        expected_path = str((self.app.project / witness["relative_path"]).resolve())
        self.assertEqual(reference["path"], expected_path)
        self.assertEqual(reference["source"], {"type": "local", "path": expected_path})
        self.assertNotEqual(reference.get("description"), witness["description"])

        provider, agent = self.native_agent()
        prompt = "reference without description"
        try:
            session_id = "ses_m3_reference_no_description"
            created = agent.command("session.create", sessionID=session_id)
            self.assertTrue(created["ok"])
            body = self.primary(agent, provider, session_id, "item_m3_reference_no_description", prompt)
            contents = list(NATIVE.chat_message_contents(body, "system"))
            full_block = witness["template"].replace("{path}", expected_path)
            self.assertFalse(any(INTRO in content or full_block in content for content in contents))
        finally:
            agent.close()
            provider.close()

    def test_default_off_primary_has_no_reference_guidance(self):
        self.app.close()
        self.app = ReferenceApp(Path(self.temp.name) / "default-off-profile", instructions=None)
        self.addCleanup(self.app.close)
        witness = self.witness()
        expected_path = str((self.app.project / witness["relative_path"]).resolve())
        provider, agent = self.native_agent(legacy=True)
        prompt = "default off reference guidance"
        try:
            session_id = "ses_m3_reference_default_off"
            created = agent.command("session.create", sessionID=session_id)
            self.assertTrue(created["ok"])
            body = self.primary(agent, provider, session_id, "item_m3_reference_default_off", prompt)
            contents = list(NATIVE.chat_message_contents(body, "system"))
            full_block = witness["template"].replace("{path}", expected_path)
            self.assertFalse(any(INTRO in content or full_block in content for content in contents))
        finally:
            agent.close()
            provider.close()

    def test_reopen_preserves_public_session_state_receipt(self):
        profile = Path(self.temp.name) / "native-profile-reopen"
        provider, agent = self.native_agent(root=profile)
        prompt = "stored reference guidance baseline"
        session_id = "ses_m3_reference_reopen"
        try:
            created = agent.command("session.create", sessionID=session_id)
            self.assertTrue(created["ok"])
            self.primary(agent, provider, session_id, "item_m3_reference_reopen", prompt)
            before = agent.command("session.history", sessionID=session_id)["result"]
            self.assertTrue(agent.command("session.awaitIdle", sessionID=session_id)["ok"])
            agent.close()
            before_receipt = self.state_receipt(profile, session_id)

            agent = NATIVE.NativeAgent(
                provider,
                profile,
                reuse=True,
                directory=self.app.directory,
                instruction_config=self.app.config,
                test_home=Path(self.temp.name) / "native-home",
                project=self.app.project,
            )
            self.assertTrue(agent.command("session.awaitIdle", sessionID=session_id)["ok"])
            after = agent.command("session.history", sessionID=session_id)["result"]
            self.assertEqual(after, before)
            self.assertTrue(agent.command("session.awaitIdle", sessionID=session_id)["ok"])
            agent.close()
            after_receipt = self.state_receipt(profile, session_id)
            self.assertEqual(
                {key: before_receipt[key] for key in ("history_sha256", "blobs_sha256", "epoch_sha256")},
                {key: after_receipt[key] for key in ("history_sha256", "blobs_sha256", "epoch_sha256")},
            )
        finally:
            if agent.process.poll() is None:
                agent.close()
            provider.close()


def wire_content_matches(content, expected):
    if isinstance(content, str):
        return content == expected
    if isinstance(content, list):
        texts = [part["text"] for part in content if isinstance(part, dict) and isinstance(part.get("text"), str)]
        return expected in texts or "".join(texts) == expected
    return False


if __name__ == "__main__":
    unittest.main()
