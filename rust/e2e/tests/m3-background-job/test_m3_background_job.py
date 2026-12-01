"""Black-box Job API checks against one temporary server profile."""

import base64
import importlib.util
import json
import os
import subprocess
import sys
import time
import unittest
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


HERE = Path(__file__).resolve().parent
TUI_TEST = HERE.parents[1] / "test_tui_mvp.py"
SPEC = importlib.util.spec_from_file_location("m3_tui_test_helper", TUI_TEST)
TUI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TUI)
CLIENT_DRIVER = HERE / "client-driver.ts"


class M3BackgroundJob(unittest.TestCase):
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

    def test_background_result_stays_visible_until_acknowledged(self):
        app = self.app
        session_id = app.create()["id"]
        self.assert_job_list_boundaries(session_id)
        job_id = "m3-job-" + uuid.uuid4().hex
        shell_id = "m3-shell-" + uuid.uuid4().hex
        gate_dir = app.root / "job-gates" / uuid.uuid4().hex
        gate_dir.mkdir(parents=True)
        env = os.environ.copy()
        env.update({
            "OPENCODE_M3_PROFILE": str(app.db.resolve()),
            "OPENCODE_M3_SESSION_ID": session_id,
            "OPENCODE_M3_JOB_ID": job_id,
            "OPENCODE_M3_SHELL_ID": shell_id,
            "OPENCODE_M3_GATE_DIR": str(gate_dir.resolve()),
            "OPENCODE_M3_CLIENT_ENTRY": os.environ["OPENCODE_M3_CLIENT_ENTRY"],
            "OPENCODE_M3_BASE_URL": app.base,
            "OPENCODE_M3_BASIC_TOKEN": TUI.TOKEN,
        })
        owner = subprocess.Popen(
            [os.environ["OPENCODE_M3_JOB_OWNER"], "--ignored", "--exact",
             "background_job_remains_visible_until_explicit_acknowledgment", "--nocapture"],
            cwd=TUI.RUST_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.addCleanup(self.stop_owner, owner, gate_dir)

        self.wait_for_marker(owner, gate_dir / "before-background.ready")
        self.assertEqual(self.observe(app.db, job_id), {"found": False})
        (gate_dir / "allow-background").write_text("continue", encoding="utf-8")
        self.wait_for_marker(owner, gate_dir / "owner.ready")
        running = self.observe(app.db, job_id)
        self.assertEqual(running["found"], True)
        self.assertEqual(running["jobID"], job_id)
        self.assertEqual(running["sessionID"], session_id)
        self.assertEqual(running["shellID"], shell_id)
        self.assertTrue(running["notificationID"])
        self.assertEqual(running["status"], "running")
        self.assertIsNone(running["output"])

        client_running = self.client_list(session_id, "running")
        self.assertEqual(len(client_running["jobs"]), 1)
        self.assert_job(client_running["jobs"][0], job_id, session_id, shell_id, "running")

        (gate_dir / "release-work").write_text("release", encoding="utf-8")
        self.wait_for_marker(owner, gate_dir / "owner.completed")
        completed = self.observe(app.db, job_id)
        self.assertEqual(completed, {
            "found": True,
            "jobID": job_id,
            "sessionID": session_id,
            "shellID": shell_id,
            "notificationID": running["notificationID"],
            "status": "completed",
            "output": "done",
        })
        self.assertEqual((gate_dir / "owned-resource.txt").read_text(encoding="utf-8"), "done")

        client_completed = self.client_list(session_id, "completed")
        self.assertEqual(len(client_completed["jobs"]), 1)
        self.assert_job(client_completed["jobs"][0], job_id, session_id, shell_id, "completed")
        self.assertEqual(self.observe(app.db, job_id), completed, "read-only observer must not acknowledge the result")

        (gate_dir / "acknowledge").write_text("ack", encoding="utf-8")
        self.wait_for_marker(owner, gate_dir / "owner.acknowledged")
        self.assertEqual(self.observe(app.db, job_id), {"found": False})
        self.assertEqual(self.client_list(session_id, "completed")["jobs"], [])
        self.assertEqual(owner.wait(timeout=5), 0)

    def test_cancelled_background_stays_visible_until_acknowledged(self):
        app = self.app
        session_id = app.create()["id"]
        job_id = "m3-job-" + uuid.uuid4().hex
        shell_id = "m3-shell-" + uuid.uuid4().hex
        gate_dir = app.root / "job-gates" / uuid.uuid4().hex
        gate_dir.mkdir(parents=True)
        owner = self.start_owner(
            "cancelled_background_job_remains_visible_until_explicit_acknowledgment",
            session_id,
            job_id,
            shell_id,
            gate_dir,
            {"OPENCODE_M3_CLIENT_ENTRY": os.environ["OPENCODE_M3_CLIENT_ENTRY"]},
        )

        self.wait_for_marker(owner, gate_dir / "owner.ready")
        (gate_dir / "cancel-job").touch()
        self.wait_for_marker(owner, gate_dir / "owner.cancelled")
        cancelled = self.observe(app.db, job_id)
        self.assertEqual(cancelled["found"], True)
        self.assertEqual(cancelled["jobID"], job_id)
        self.assertEqual(cancelled["sessionID"], session_id)
        self.assertEqual(cancelled["shellID"], shell_id)
        self.assertTrue(cancelled["notificationID"])
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertIsNone(cancelled["output"])
        self.assert_job(
            self.client_list(session_id, "cancelled")["jobs"][0],
            job_id,
            session_id,
            shell_id,
            "cancelled",
        )
        self.assertEqual(self.observe(app.db, job_id), cancelled, "reads must not acknowledge cancellation")

        (gate_dir / "acknowledge").touch()
        self.wait_for_marker(owner, gate_dir / "owner.acknowledged")
        self.assertEqual(self.observe(app.db, job_id), {"found": False})
        self.assertEqual(self.client_list(session_id, "cancelled")["jobs"], [])
        self.assertEqual(owner.wait(timeout=5), 0)

    def test_completed_background_recovers_after_storage_fault(self):
        self.run_fault_case("success")

    def test_error_background_recovers_after_storage_fault(self):
        self.run_fault_case("error")

    def run_fault_case(self, outcome):
        app = self.app
        session_id = app.create()["id"]
        job_id = "m3-job-" + uuid.uuid4().hex
        shell_id = "m3-shell-" + uuid.uuid4().hex
        gate_dir = app.root / "job-gates" / uuid.uuid4().hex
        gate_dir.mkdir(parents=True)
        owner = self.start_owner(
            "background_" + outcome + "_recovers_after_terminal_storage_fault",
            session_id,
            job_id,
            shell_id,
            gate_dir,
            {"OPENCODE_M3_JOB_OUTCOME": outcome},
        )
        fault_active = False
        try:
            self.wait_for_marker(owner, gate_dir / "owner.ready")
            fault_active = True
            self.set_job_fault("on", app.db, job_id)
            (gate_dir / "release-work").write_text("release", encoding="utf-8")
            self.wait_for_marker(owner, gate_dir / "owner.storage-faulted")

            running = self.observe(app.db, job_id)
            self.assertEqual(running["found"], True)
            self.assertEqual(running["jobID"], job_id)
            self.assertEqual(running["sessionID"], session_id)
            self.assertEqual(running["shellID"], shell_id)
            self.assertTrue(running["notificationID"])
            self.assertEqual(running["status"], "running")
            self.assertEqual(self.client_list(session_id, "running")["jobs"][0]["id"], job_id)

            self.set_job_fault("off", app.db, job_id)
            fault_active = False
            (gate_dir / "retry-after-off").write_text("retry ack", encoding="utf-8")
            self.wait_for_marker(owner, gate_dir / "owner.ack-storage-after-off")
            self.assertEqual(self.observe(app.db, job_id), running)
            self.assertEqual(self.client_list(session_id, "running")["jobs"][0]["id"], job_id)

            (gate_dir / "recover").write_text("recover", encoding="utf-8")
            self.wait_for_marker(owner, gate_dir / "owner.recovered")
            terminal_status = "completed" if outcome == "success" else "error"
            terminal = self.observe(app.db, job_id)
            expected_terminal = {
                "found": True,
                "jobID": job_id,
                "sessionID": session_id,
                "shellID": shell_id,
                "notificationID": running["notificationID"],
                "status": terminal_status,
                "output": "done" if outcome == "success" else None,
            }
            if outcome == "error":
                expected_terminal["error"] = "expected error"
            self.assertEqual(terminal, expected_terminal)
            self.assertEqual((gate_dir / "callback-ran").read_bytes(), b"")
            self.assertEqual((gate_dir / "owned-resource.txt").read_text(encoding="utf-8"), outcome)
            client_terminal = self.client_list(session_id, terminal_status)
            self.assertEqual(len(client_terminal["jobs"]), 1)
            self.assert_job(client_terminal["jobs"][0], job_id, session_id, shell_id, terminal_status)

            (gate_dir / "acknowledge-recovered").write_text("ack", encoding="utf-8")
            self.wait_for_marker(owner, gate_dir / "owner.acknowledged")
            self.assertEqual(self.observe(app.db, job_id), {"found": False})
            self.assertEqual(self.client_list(session_id, terminal_status)["jobs"], [])
            self.assertEqual(owner.wait(timeout=5), 0)
        finally:
            if fault_active:
                self.set_job_fault("off", app.db, job_id)

    def test_early_background_ack_is_not_restored_after_completion(self):
        app = self.app
        session_id = app.create()["id"]
        job_id = "m3-job-" + uuid.uuid4().hex
        shell_id = "m3-shell-" + uuid.uuid4().hex
        gate_dir = app.root / "job-gates" / uuid.uuid4().hex
        gate_dir.mkdir(parents=True)
        owner = self.start_owner(
            "background_early_ack_does_not_restore_marker_after_completion",
            session_id,
            job_id,
            shell_id,
            gate_dir,
        )
        self.wait_for_marker(owner, gate_dir / "owner.ready")
        self.assertEqual(self.observe(app.db, job_id)["status"], "running")
        (gate_dir / "early-ack").write_text("ack", encoding="utf-8")
        self.wait_for_marker(owner, gate_dir / "owner.acknowledged-early")
        self.assertEqual(self.observe(app.db, job_id), {"found": False})

        (gate_dir / "release-work").write_text("release", encoding="utf-8")
        self.wait_for_marker(owner, gate_dir / "owner.completed")
        self.assertEqual(self.observe(app.db, job_id), {"found": False})
        self.assertEqual((gate_dir / "owned-resource.txt").read_text(encoding="utf-8"), "done")
        self.assertEqual((gate_dir / "callback-ran").read_bytes(), b"")
        self.assertEqual(owner.wait(timeout=5), 0)

    def start_owner(self, test_name, session_id, job_id, shell_id, gate_dir, extra_env=None):
        env = os.environ.copy()
        env.update({
            "OPENCODE_M3_PROFILE": str(self.app.db.resolve()),
            "OPENCODE_M3_SESSION_ID": session_id,
            "OPENCODE_M3_JOB_ID": job_id,
            "OPENCODE_M3_SHELL_ID": shell_id,
            "OPENCODE_M3_GATE_DIR": str(gate_dir.resolve()),
        })
        env.update(extra_env or {})
        owner = subprocess.Popen(
            [os.environ["OPENCODE_M3_JOB_OWNER"], "--ignored", "--exact", test_name, "--nocapture"],
            cwd=TUI.RUST_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.addCleanup(self.stop_owner, owner, gate_dir)
        return owner

    def set_job_fault(self, mode, profile, job_id):
        result = subprocess.run(
            [sys.executable, os.environ["OPENCODE_M3_JOB_FAULT"], mode, str(profile), job_id],
            cwd=TUI.RUST_DIR,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=8,
            check=False,
        )
        self.assertEqual(result.returncode, 0, "public job fault operator failed")

    def assert_job_list_boundaries(self, session_id):
        known_other_kind = self.app.call(
            "GET",
            "/api/experimental/job?" + urlencode({"sessionID": session_id, "kind": "image"}),
        )
        self.assertEqual(known_other_kind, (200, {"data": []}))

        unknown_session = self.app.call(
            "GET",
            "/api/experimental/job?" + urlencode({"sessionID": "unknown-session", "kind": "shell"}),
        )
        self.assertEqual(unknown_session[0], 404)

        descendants = self.app.call(
            "GET",
            "/api/experimental/job?" + urlencode({
                "sessionID": session_id,
                "kind": "shell",
                "descendants": "true",
            }),
        )
        self.assertEqual(descendants[0], 501)

        request = Request(self.app.base + "/api/experimental/job?" + urlencode({
            "sessionID": session_id,
            "kind": "shell",
        }))
        try:
            with urlopen(request, timeout=5) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
        self.assertEqual(status, 401)

    def wait_for_marker(self, owner, path, timeout=35):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if path.exists():
                return
            if owner.poll() is not None:
                self.fail("Rust public API owner exited before publishing the expected test gate")
            time.sleep(0.02)
        self.fail("bounded test gate was not reached")

    def observe(self, profile, job_id):
        result = subprocess.run(
            [sys.executable, os.environ["OPENCODE_M3_JOB_OBSERVER"], str(profile), job_id],
            cwd=TUI.RUST_DIR,
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        self.assertEqual(result.returncode, 0, "public readback operator failed")
        return json.loads(result.stdout)

    def client_list(self, session_id, status):
        env = os.environ.copy()
        env.update({
            "OPENCODE_M3_CLIENT_ENTRY": os.environ["OPENCODE_M3_CLIENT_ENTRY"],
            "OPENCODE_M3_BASE_URL": self.app.base,
            "OPENCODE_M3_SESSION_ID": session_id,
            "OPENCODE_M3_BASIC_TOKEN": TUI.TOKEN,
            "OPENCODE_M3_JOB_STATUS": status,
        })
        result = subprocess.run(
            [os.environ["OPENCODE_BUN"], "run", str(CLIENT_DRIVER)],
            cwd=TUI.RUST_DIR,
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode, 0, "unchanged 2.3.2 Promise client request failed")
        value = json.loads(result.stdout)
        self.assertEqual(value["requests"], [{
            "method": "GET",
            "path": "/api/experimental/job",
            "status": 200,
        }])
        return value

    def assert_job(self, item, job_id, session_id, shell_id, status):
        self.assertEqual(item["kind"], "shell")
        self.assertEqual(item["id"], job_id)
        self.assertEqual(item["sessionID"], session_id)
        self.assertEqual(item["shellID"], shell_id)
        self.assertEqual(item["command"], "echo done")
        self.assertEqual(item["status"], status)
        self.assertIsInstance(item["time"]["started"], int)
        if status in ("completed", "error", "cancelled"):
            self.assertIsInstance(item["time"]["completed"], int)

    def stop_owner(self, owner, gate_dir):
        (gate_dir / "release-work").touch(exist_ok=True)
        (gate_dir / "allow-background").touch(exist_ok=True)
        (gate_dir / "acknowledge").touch(exist_ok=True)
        (gate_dir / "early-ack").touch(exist_ok=True)
        (gate_dir / "retry-after-off").touch(exist_ok=True)
        (gate_dir / "recover").touch(exist_ok=True)
        (gate_dir / "acknowledge-recovered").touch(exist_ok=True)
        if owner.poll() is None:
            owner.terminate()
            try:
                owner.wait(timeout=3)
            except subprocess.TimeoutExpired:
                owner.kill()
                owner.wait(timeout=3)


if __name__ == "__main__":
    unittest.main()
