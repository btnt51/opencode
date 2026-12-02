"""Public checks for preserving a Session's local placement across reopen."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.request import Request, urlopen


E2E = Path(__file__).resolve().parents[2]
RUST_DIR = E2E.parent
sys.path.insert(0, str(E2E))

from test_tui_mvp import App, Provider, TOKEN


class SessionLocationTests(unittest.TestCase):
    def test_admit_only_rejects_changed_directory_then_resumes_at_original_location(self):
        temporary = tempfile.TemporaryDirectory(prefix="m3-session-location-")
        root = Path(temporary.name)
        provider = Provider()
        app = None
        try:
            app = App(self, provider=provider, root=root)
            session = app.create()
            session_id = session["id"]
            item_id = "placement-pending-A"
            text = "resume at original location"

            status, admitted = app.call(
                "POST",
                f"/api/session/{session_id}/prompt",
                {"id": item_id, "text": text, "resume": False},
            )
            self.assertEqual(status, 200)
            self.assertEqual(admitted["data"]["id"], item_id)
            self.assertEqual(admitted["data"]["payload"]["text"], text)
            self.assertEqual(admitted["data"]["sessionID"], session_id)
            self.assertEqual(session["location"]["directory"], str(app.directory))
            inbox_status, inbox = app.call("GET", f"/api/session/{session_id}/inbox")
            self.assertEqual(inbox_status, 200)
            self.assertEqual([entry["id"] for entry in inbox["data"]], [item_id])
            self.assertEqual(provider.requests, [])

            app.stop()
            directory_b = root / "other-project"
            directory_b.mkdir()
            env = os.environ.copy()
            env.update(
                {
                    "OPENCODE_RUST_HTTP_TOKEN": TOKEN,
                    "OPENCODE_TEST_HOME": str(root / "home"),
                    "XDG_CONFIG_HOME": str(root / "config"),
                    "XDG_DATA_HOME": str(root / "data"),
                    "XDG_STATE_HOME": str(root / "state"),
                }
            )
            env.pop("OPENROUTER_API_KEY", None)
            mismatch = subprocess.run(
                [
                    os.environ["OPENCODE_RUST_BIN"],
                    "serve",
                    "--db",
                    str(app.db),
                    "--directory",
                    str(directory_b),
                    "--base-url",
                    provider.url,
                    "--model",
                    "fixture",
                    "--bun",
                    os.environ["OPENCODE_BUN"],
                    "--host",
                    os.environ["OPENCODE_BRIDGE_HOST"],
                    "--port",
                    "0",
                    "--timeout-ms",
                    "15000",
                    "--max-steps",
                    "1",
                    "--tool-policy",
                    "none",
                    "--tui-compat",
                    "on",
                ],
                cwd=RUST_DIR,
                env=env,
                capture_output=True,
                text=True,
                timeout=70,
            )
            self.assertNotEqual(mismatch.returncode, 0)
            self.assertIn("DIRECTORY_MISMATCH", mismatch.stdout + mismatch.stderr)
            self.assertEqual(provider.requests, [])

            reopened = App(self, provider=provider, root=root)
            app = reopened
            loaded_status, loaded = reopened.call("GET", f"/api/session/{session_id}")
            self.assertEqual(loaded_status, 200)
            self.assertEqual(loaded["data"]["id"], session_id)
            self.assertEqual(loaded["data"]["location"]["directory"], str(reopened.directory))
            self.assertEqual(str(reopened.directory), str(root / "project"))

            def command(operation, request_id):
                request = Request(
                    reopened.base + "/experimental/m2/command",
                    data=json.dumps({"id": request_id, "op": operation, "sessionID": session_id}).encode(),
                    headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
                )
                with urlopen(request, timeout=5) as response:
                    return response.status, json.loads(response.read())

            resume_status, resumed = command("session.resume", "placement-resume-A")
            self.assertEqual(resume_status, 200)
            self.assertEqual(resumed, {"id": "placement-resume-A", "ok": True, "result": None})
            idle_status, idle = command("session.awaitIdle", "placement-idle-A")
            self.assertEqual(idle_status, 200)
            self.assertTrue(idle["ok"])

            history_status, history = command("session.history", "placement-history-A")
            self.assertEqual(history_status, 200)
            self.assertTrue(history["ok"])
            self.assertEqual(history["result"]["lastExecution"]["status"], "completed")
            self.assertEqual(history["result"]["lastExecution"]["itemID"], item_id)

            self.assertEqual(len(provider.requests), 1)
            self.assertEqual(
                [message["content"] for message in provider.requests[0]["messages"] if message.get("role") == "user"],
                [text],
            )
            messages_status, messages = reopened.call(
                "GET", f"/api/session/{session_id}/message?limit=20&order=asc"
            )
            self.assertEqual(messages_status, 200)
            user_messages = [message for message in messages["data"] if message.get("type") == "user"]
            self.assertEqual(len(user_messages), 1)
            self.assertEqual(user_messages[0]["id"], item_id)
            self.assertEqual(user_messages[0]["text"], text)
            self.assertTrue(any(message.get("type") == "assistant" for message in messages["data"]))
            inbox_status, inbox = reopened.call("GET", f"/api/session/{session_id}/inbox")
            self.assertEqual(inbox_status, 200)
            self.assertEqual(inbox["data"], [])
            loaded_status, loaded = reopened.call("GET", f"/api/session/{session_id}")
            self.assertEqual(loaded_status, 200)
            self.assertEqual(loaded["data"]["id"], session_id)
            self.assertEqual(loaded["data"]["location"]["directory"], str(root / "project"))
        finally:
            if app is not None:
                app.close()
            provider.close()
            temporary.cleanup()
