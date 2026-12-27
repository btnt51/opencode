import base64
import json
import os
import queue
import secrets
import string
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


TIMEOUT = 20
OWNER_TIMEOUT = 180


class NativeClientJobs(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ocn04-jobs-")
        self.addCleanup(self._cleanup)
        self.root = Path(self.temp.name)
        self.server = None
        self.server_url = None
        self.server_reader = None
        self.owner = None
        self.project = self.root / "project"
        self.project.mkdir()
        self.profile_dir = self.root / "profile"
        self.profile_dir.mkdir()
        self.empty_instructions = self.root / "empty-instructions"
        self.empty_instructions.mkdir()
        self.gate_dir = self.root / "gates"
        self.gate_dir.mkdir()
        self.db = self.profile_dir / "session.sqlite"
        self.token = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(40))
        self.permission_config = self.root / "permission.json"
        self.permission_config.write_text(
            json.dumps(
                {
                    "projectID": "ocn4",
                    "agentRules": [{"action": "*", "resource": "*", "effect": "ask"}],
                }
            )
        )

        self._required_env("OPENCODE_RUST_BIN")
        self._required_env("OPENCODE_BUN")
        self._required_env("OPENCODE_BRIDGE_HOST")
        self.owner_executable = self._required_env("OPENCODE_OCN_JOB_OWNER")

        subprocess.run(["git", "init", "-q", str(self.project)], check=True, timeout=TIMEOUT)
        self.server_url = self._start_server()
        self.root_id = self._create_session()
        self.child_id = self._create_session(parent_id=self.root_id)
        self.grandchild_id = self._create_session(parent_id=self.child_id)
        self.other_id = self._create_session()
        self._assert_session_lists()
        self.assertEqual(self._jobs({"sessionID": self.root_id, "descendants": "true"}), [])

    def _cleanup(self):
        if self.owner is not None and self.owner.poll() is None:
            if self.gate_dir.exists():
                self._touch("allow-background")
                for job_id in (
                    "ocn04-root",
                    "ocn04-child",
                    "ocn04-grandchild",
                    "ocn04-other",
                    "ocn04-foreground",
                ):
                    self._touch("release-" + job_id)
                    self._touch("acknowledge-" + job_id)
            self._stop_process(self.owner, 5)
        if self.server is not None:
            self._stop_server()
        self.temp.cleanup()

    def test_job_listing_sessions_restart_and_acknowledgment(self):
        cases = [
            {"session_id": self.root_id, "job_id": "ocn04-root", "shell_id": "ocn04-shell-root"},
            {"session_id": self.child_id, "job_id": "ocn04-child", "shell_id": "ocn04-shell-child"},
            {"session_id": self.grandchild_id, "job_id": "ocn04-grandchild", "shell_id": "ocn04-shell-grandchild"},
            {"session_id": self.other_id, "job_id": "ocn04-other", "shell_id": "ocn04-shell-other"},
            {"session_id": self.root_id, "job_id": "ocn04-foreground", "shell_id": "ocn04-shell-foreground"},
        ]
        env = os.environ.copy()
        env["OPENCODE_OCN_PROFILE"] = str(self.db)
        env["OPENCODE_OCN_GATE_DIR"] = str(self.gate_dir)
        env["OPENCODE_OCN_JOB_CASES"] = json.dumps(cases)
        self.owner = subprocess.Popen(
            [self.owner_executable, "--ignored", "--exact", "ocn_job_owner", "--nocapture"],
            cwd=self.project,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        started = self._wait_json("started.json")
        self.assertEqual(len(started), len(cases))
        self.assertEqual(self._jobs(), [])
        self._touch("allow-background")
        ready = self._wait_json("owner.ready.json")
        self.assertEqual(len(ready["jobs"]), len(cases) - 1)
        self.assertTrue(all(item["notification_id"] for item in ready["jobs"]))

        running = self._jobs()
        self.assertEqual({item["id"] for item in running}, {case["job_id"] for case in cases[:-1]})
        for item in running:
            self.assertEqual(item["kind"], "shell")
            self.assertIn(item["sessionID"], {self.root_id, self.child_id, self.grandchild_id, self.other_id})
            self.assertTrue(item["shellID"])
            self.assertTrue(item["command"])
            self.assertEqual(item["status"], "running")
            self.assertGreater(item["time"]["started"], 0)
            self.assertNotIn("output", item)

        direct = self._jobs({"sessionID": self.root_id})
        self.assertEqual({item["id"] for item in direct}, {"ocn04-root"})
        direct_with_false = self._jobs({"sessionID": self.root_id, "descendants": "false"})
        self.assertEqual([item["id"] for item in direct_with_false], ["ocn04-root"])
        self.assertEqual(self._jobs({"sessionID": self.other_id})[0]["id"], "ocn04-other")
        running_ids = [item["id"] for item in running]
        self.assertEqual([item["id"] for item in self._jobs()], running_ids)
        self.assertEqual([item["id"] for item in self._jobs({"descendants": "true"})], running_ids)
        self.assertEqual([item["id"] for item in self._jobs({"descendants": "false"})], running_ids)
        self.assertEqual([item["id"] for item in self._jobs({"kind": "shell", "status": "running"})], running_ids)
        descendants = self._jobs({"sessionID": self.root_id, "descendants": "true"})
        descendant_ids = [item["id"] for item in descendants]
        self.assertEqual(set(descendant_ids), {"ocn04-root", "ocn04-child", "ocn04-grandchild"})
        self.assertEqual(descendant_ids, [job_id for job_id in running_ids if job_id != "ocn04-other"])
        self.assertEqual(
            [
                item["id"]
                for item in self._jobs(
                    {
                        "sessionID": self.root_id,
                        "descendants": "true",
                        "kind": "shell",
                        "status": "running",
                    }
                )
            ],
            descendant_ids,
        )
        for kind in ("subagent", "image", "codemode"):
            self.assertEqual(self._jobs({"kind": kind}), [])
        self.assertEqual(self._jobs({"status": "completed"}), [])
        self.assertEqual(self._jobs({"status": "error"}), [])
        self.assertEqual(self._jobs({"status": "cancelled"}), [])
        self._expect_http_error("GET", "/api/experimental/job?sessionID=ocn04-unknown", 404)
        self._expect_http_error("GET", "/api/experimental/job?unknown=1", 400)
        self._expect_http_error("GET", "/api/experimental/job?kind=shell&kind=image", 400)
        self._expect_http_error("GET", "/api/experimental/job?descendants=maybe", 400)
        self._expect_http_error("GET", "/api/experimental/job?kind=unknown", 400)
        self._expect_http_error("GET", "/api/experimental/job?status=unknown", 400)
        self._expect_http_error("GET", "/api/experimental/job", 401, auth="Basic invalid")

        self._touch("release-ocn04-root")
        root_completion = self._wait_json("completed-ocn04-root.json")
        completed_root = self._jobs({"sessionID": self.root_id, "status": "completed"})
        self.assertEqual([item["id"] for item in completed_root], ["ocn04-root"])
        self.assertNotIn("output", completed_root[0])
        self.assertEqual(root_completion["output"], "ocn04-output-ocn04-root")
        self.assertEqual((self.gate_dir / "artifact-ocn04-root.txt").read_text(), "ocn04-output-ocn04-root")

        self._stop_server()
        self.server_url = self._start_server(tui_compat=False)
        self._expect_http_error(
            "GET",
            "/api/experimental/job?descendants=true",
            501,
            auth="Bearer " + self.token,
        )

        self._stop_server()
        self.server_url = self._start_server(tui_compat="coding", tool_policy="coding")
        direct_after_restart = self._jobs({"sessionID": self.root_id})
        self.assertEqual({item["id"] for item in direct_after_restart}, {"ocn04-root"})
        mixed = self._jobs()
        mixed_status = {item["id"]: item["status"] for item in mixed}
        self.assertEqual(
            mixed_status,
            {
                "ocn04-root": "completed",
                "ocn04-child": "running",
                "ocn04-grandchild": "running",
                "ocn04-other": "running",
            },
        )
        coding_descendants = self._jobs({"sessionID": self.root_id, "descendants": "true"})
        coding_descendant_ids = [item["id"] for item in coding_descendants]
        self.assertEqual(
            set(coding_descendant_ids),
            {"ocn04-root", "ocn04-child", "ocn04-grandchild"},
        )
        self.assertEqual(
            [
                item["id"]
                for item in self._jobs(
                    {
                        "sessionID": self.root_id,
                        "descendants": "true",
                        "kind": "shell",
                        "status": "running",
                    }
                )
            ],
            [job_id for job_id in coding_descendant_ids if job_id != "ocn04-root"],
        )
        self.assertEqual(
            [
                item["id"]
                for item in self._jobs(
                    {
                        "sessionID": self.root_id,
                        "descendants": "true",
                        "kind": "shell",
                        "status": "completed",
                    }
                )
            ],
            [job_id for job_id in coding_descendant_ids if job_id == "ocn04-root"],
        )
        self.assertEqual([item["id"] for item in self._jobs({"sessionID": self.root_id, "descendants": "false"})], ["ocn04-root"])
        self.assertEqual(
            {item["id"] for item in self._jobs({"descendants": "true"})},
            {"ocn04-root", "ocn04-child", "ocn04-grandchild", "ocn04-other"},
        )
        self.assertEqual(self._session(self.child_id)["parentID"], self.root_id)
        self.assertEqual(self._session(self.grandchild_id)["parentID"], self.child_id)
        self.assertEqual(self._session(self.child_id)["location"]["directory"], str(self.project))
        self.assertEqual(self._session(self.grandchild_id)["location"]["directory"], str(self.project))
        self._assert_session_lists()

        expected = {
            "ocn04-root": (self.root_id, "completed-ocn04-root.json"),
            "ocn04-child": (self.child_id, "completed-ocn04-child.json"),
            "ocn04-grandchild": (self.grandchild_id, "completed-ocn04-grandchild.json"),
            "ocn04-other": (self.other_id, "completed-ocn04-other.json"),
        }
        completion_data = {"ocn04-root": root_completion}
        for job_id, (session_id, completion_file) in expected.items():
            if job_id not in completion_data:
                self._touch("release-" + job_id)
                completion_data[job_id] = self._wait_json(completion_file)
            completed = self._jobs({"sessionID": session_id, "status": "completed"})
            self.assertEqual({item["id"] for item in completed}, {job_id})
            self.assertIn("completed", completed[0]["time"])
            self.assertNotIn("output", completed[0])
            self.assertEqual(completion_data[job_id]["status"], "completed")
            self.assertEqual(completion_data[job_id]["output"], "ocn04-output-" + job_id)
            artifact = self.gate_dir / ("artifact-" + job_id + ".txt")
            self.assertEqual(artifact.read_text(), "ocn04-output-" + job_id)

        self._touch("release-ocn04-foreground")
        self._wait_path("artifact-ocn04-foreground.txt")
        completed_ids = {item["id"] for item in self._jobs({"status": "completed"})}
        self.assertEqual(completed_ids, set(expected))
        self.assertEqual({item["id"] for item in self._jobs({"status": "completed"})}, completed_ids)
        self._touch("acknowledge-ocn04-child")
        self._wait_path("acknowledged-ocn04-child")
        remaining = self._jobs()
        self.assertNotIn("ocn04-child", {item["id"] for item in remaining})
        self.assertEqual(
            {item["id"] for item in remaining},
            {"ocn04-root", "ocn04-grandchild", "ocn04-other"},
        )

        for job_id in ("ocn04-root", "ocn04-grandchild", "ocn04-other"):
            self._touch("acknowledge-" + job_id)
            self._wait_path("acknowledged-" + job_id)
        self.assertEqual(self._jobs(), [])
        self.owner.wait(timeout=OWNER_TIMEOUT)
        self.assertEqual(self.owner.returncode, 0)
        self.assertTrue(self._wait_json("owner.done.json")["ok"])

    def test_session_parent_validation(self):
        response = self._request("POST", "/api/session", {"parentID": ""}, expected=(400,))
        self.assertEqual(response["status"], 400)
        self._request("POST", "/api/session", {"parentID": 7}, expected=(400,))
        self._request("POST", "/api/session", {"parentID": "ocn04-unknown"}, expected=(404,))

    def _create_session(self, parent_id=None):
        body = {"location": {"directory": str(self.project)}} if parent_id is None else {"parentID": parent_id}
        result = self._request("POST", "/api/session", body)
        return result["data"]["id"]

    def _session(self, session_id):
        return self._request("GET", "/api/session/" + urllib.parse.quote(session_id, safe=""))["data"]

    def _assert_session_lists(self):
        expected_parent = {
            self.root_id: None,
            self.child_id: self.root_id,
            self.grandchild_id: self.child_id,
            self.other_id: None,
        }
        for parent_id, expected_ids in (
            (self.root_id, {self.child_id}),
            (self.child_id, {self.grandchild_id}),
            (self.grandchild_id, set()),
            ("ses_ocn_missing", set()),
            ("null", {self.root_id, self.other_id}),
            (None, set(expected_parent)),
        ):
            query = {"limit": 200, "order": "desc"}
            if parent_id is not None:
                query["parentID"] = parent_id
            response = self._request("GET", "/api/session?" + urllib.parse.urlencode(query))
            self.assertIsInstance(response.get("cursor"), dict)
            sessions = response["data"]
            self.assertEqual(len(sessions), len(expected_ids))
            self.assertEqual({item["id"] for item in sessions}, expected_ids)
            for item in sessions:
                self.assertEqual(item.get("parentID"), expected_parent[item["id"]])

        query = urllib.parse.urlencode({"limit": 1, "order": "desc", "parentID": self.root_id})
        response = self._request("GET", "/api/session?" + query)
        self.assertIsInstance(response.get("cursor"), dict)
        self.assertEqual([item["id"] for item in response["data"]], [self.child_id])
        self.assertEqual(response["data"][0].get("parentID"), self.root_id)

    def _jobs(self, query=None, auth=None):
        url = "/api/experimental/job"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        return self._request("GET", url, auth=auth)["data"]

    def _request(self, method, path, body=None, expected=(200,), auth=None):
        headers = {}
        if auth is None:
            credential = base64.b64encode(("opencode:" + self.token).encode()).decode()
            auth = "Basic " + credential
        headers["Authorization"] = auth
        data = None if body is None else json.dumps(body).encode()
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.server_url + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                status = response.status
                payload = response.read()
        except urllib.error.HTTPError as error:
            status = error.code
            payload = error.read()
        self.assertIn(status, expected, "unexpected HTTP status " + str(status))
        if status != 200:
            return {"status": status}
        return json.loads(payload)

    def _expect_http_error(self, method, path, status, auth=None):
        self._request(method, path, expected=(status,), auth=auth)

    def _start_server(self, tui_compat="on", tool_policy="none"):
        self.server_url = None
        env = os.environ.copy()
        env["OPENCODE_RUST_HTTP_TOKEN"] = self.token
        env["OPENCODE_DISABLE_FREE_MODELS"] = "1"
        command = [
            self._required_env("OPENCODE_RUST_BIN"),
            "serve",
            "--port",
            "0",
            "--db",
            str(self.db),
            "--directory",
            str(self.project),
            "--base-url",
            "http://127.0.0.1:0/v1",
            "--model",
            "fixture",
            "--bun",
            self._required_env("OPENCODE_BUN"),
            "--host",
            self._required_env("OPENCODE_BRIDGE_HOST"),
            "--step-accounting",
            "logical",
            "--instructions",
            "v2",
            "--instruction-config",
            str(self.empty_instructions),
            "--model-route",
            "openai-chat",
            "--tool-policy",
            tool_policy,
        ]
        if tui_compat:
            command.extend(["--tui-compat", tui_compat])
        if tool_policy == "coding":
            command.extend(["--permission-config", str(self.permission_config)])
        self.server = subprocess.Popen(
            command,
            cwd=self.project,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        lines = queue.Queue()
        self.server_reader = threading.Thread(
            target=lambda: [lines.put(line) for line in self.server.stdout],
            daemon=True,
        )
        self.server_reader.start()
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if self.server.poll() is not None:
                self.fail("server exited before public ready event")
            try:
                line = lines.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("event") == "ready" and isinstance(event.get("url"), str):
                return event["url"].rstrip("/")
        self.fail("server did not emit public ready event within 90 seconds")

    def _stop_server(self):
        if self.server is None:
            return
        if self.server.poll() is None and self.server_url is not None:
            path = self.server_url + "/experimental/m2/command"
            data = json.dumps({"id": "close", "op": "close"}).encode()
            request = urllib.request.Request(
                path,
                data=data,
                headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=TIMEOUT):
                    pass
            except (urllib.error.URLError, TimeoutError):
                pass
        self._stop_process(self.server, 10)
        if self.server_reader is not None:
            self.server_reader.join(timeout=1)
            self.server_reader = None
        if self.server.stdout is not None:
            self.server.stdout.close()
        self.server = None

    def _stop_process(self, process, timeout):
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

    def _wait_json(self, name):
        path = self.gate_dir / name
        self._wait_path(name)
        return json.loads(path.read_text())

    def _wait_path(self, name):
        path = self.gate_dir / name
        deadline = time.monotonic() + OWNER_TIMEOUT
        while time.monotonic() < deadline:
            if path.exists():
                return
            if self.owner is not None and self.owner.poll() is not None:
                self.fail("owner exited before publishing " + name)
            time.sleep(0.02)
        self.fail("owner did not publish " + name + " within 180 seconds")

    def _touch(self, name):
        (self.gate_dir / name).touch()

    def _required_env(self, name):
        value = os.environ.get(name)
        if not value:
            self.fail("missing required environment variable " + name)
        return value


if __name__ == "__main__":
    unittest.main()
