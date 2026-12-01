"""Black-box V2 cancellation checks using the existing public test harness."""

import base64
import importlib.util
import json
import os
import subprocess
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


HERE = Path(__file__).resolve().parent
TUI_TEST = HERE.parents[1] / "test_tui_mvp.py"
SPEC = importlib.util.spec_from_file_location("m3_tui_test_helper", TUI_TEST)
TUI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TUI)


class M3InboxCancel(unittest.TestCase):
    def setUp(self):
        self.app = TUI.App.__new__(TUI.App)
        self.addCleanup(self.close_app)
        TUI.App.__init__(self.app, self)

    def close_app(self):
        try:
            self.app.stop()
        except Exception:
            pass
        try:
            if self.app.owns_provider:
                self.app.provider.close()
        except Exception:
            pass
        try:
            if self.app.temp is not None:
                self.app.temp.cleanup()
        except Exception:
            pass

    def api(self, method, path, body=None):
        auth = "Basic " + base64.b64encode(("opencode:" + TUI.TOKEN).encode()).decode()
        request = Request(self.app.base + path,
                          data=None if body is None else json.dumps(body).encode(),
                          headers={"Authorization": auth, "Content-Type": "application/json"},
                          method=method)
        try:
            with urlopen(request, timeout=5) as response:
                payload = response.read()
                return response.status, json.loads(payload) if payload else None
        except HTTPError as error:
            payload = error.read()
            return error.code, json.loads(payload) if payload else None

    def test_promise_client_cancel_and_readmission(self):
        app = self.app
        session_id = app.create()["id"]
        status, body = self.api("DELETE", f"/api/session/{session_id}/inbox/unknown-item")
        self.assertEqual((status, body), (204, None))
        self.assertEqual(self.api("DELETE", "/api/session/unknown-session/inbox/unknown-item")[0], 404)
        env = os.environ.copy()
        env.update({
            "OPENCODE_M3_CLIENT_ENTRY": os.environ["OPENCODE_M3_CLIENT_ENTRY"],
            "OPENCODE_M3_BASE_URL": app.base,
            "OPENCODE_M3_SESSION_ID": session_id,
            "OPENCODE_M3_BASIC_TOKEN": TUI.TOKEN,
        })
        driver = HERE / "client-driver.ts"
        completed = subprocess.run([os.environ["OPENCODE_BUN"], "run", str(driver)],
                                   cwd=HERE.parents[2], env=env, capture_output=True,
                                   text=True, timeout=35, check=False)
        self.assertEqual(completed.returncode, 0, "Promise client flow failed")
        try:
            result = json.loads(completed.stdout.strip().splitlines()[-1])
        except (IndexError, ValueError):
            self.fail("Promise client did not return its public result record")
        self.assertEqual(result["cancelResultsUndefined"], [True, True, True])
        self.assertEqual(result["httpStatuses"], [200, 200, 204, 204, 200, 204])
        self.assertEqual(result["pendingAfterCancel"], [{"id": "keep-b", "text": "sentinel-b", "metadata": {"source": "sentinel"}}])
        self.assertTrue(result["bUnchangedAfterCancel"])
        self.assertTrue(result["bUnchangedAfterRepeat"])
        self.assertEqual(len(result["cancelRequests"]), 3)
        self.assertTrue(all(entry["method"] == "DELETE" and entry["path"].endswith("/inbox/cancel-a") and
                            entry["status"] == 204 for entry in result["cancelRequests"]))
        self.assertEqual(result["readmissionText"], "cancel-new")
        self.assertEqual(result["readmissionMetadata"], {"source": "new"})
        self.assertEqual(result["finalItemIDs"], ["keep-b"])

        self.assertEqual(app.provider.requests, [])
        status, page = app.call("GET", f"/api/session/{session_id}/message?limit=20&order=asc")
        self.assertEqual(status, 200)
        users_before_resume = [message["text"] for message in page["data"] if message.get("type") == "user"]
        self.assertEqual(users_before_resume, [])

        watch = app.watch()
        self.addCleanup(watch.close)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        resume = {"id": "m3-cancel-resume", "op": "session.resume", "sessionID": session_id}
        request = Request(app.base + "/experimental/m2/command", data=json.dumps(resume).encode(),
                          headers={"Authorization": "Bearer " + TUI.TOKEN,
                                   "Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            resumed = json.loads(response.read())
        self.assertEqual(resumed, {"id": resume["id"], "ok": True, "result": None})
        events = watch.collect(lambda event: event.get("type") == "session.execution.succeeded" and
                               event.get("data", {}).get("sessionID") == session_id, timeout=12)
        self.assertTrue(any(event.get("type") == "session.execution.succeeded" and
                            event.get("data", {}).get("sessionID") == session_id for event in events))
        self.assertEqual(len(app.provider.requests), 1)
        self.assertEqual(app.provider.requests[0]["messages"][-1]["content"], "sentinel-b")
        status, page = app.call("GET", f"/api/session/{session_id}/message?limit=20&order=asc")
        self.assertEqual(status, 200)
        users = [message["text"] for message in page["data"] if message.get("type") == "user"]
        self.assertEqual(users, ["sentinel-b"])


if __name__ == "__main__":
    unittest.main()
