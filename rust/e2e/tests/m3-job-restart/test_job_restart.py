"""Public restart/recovery checks for native background shell jobs."""

import json
import os
import signal
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.request import Request, urlopen


E2E_ROOT = Path(__file__).resolve().parents[2]
RUST_ROOT = E2E_ROOT.parent
sys.path.insert(0, str(E2E_ROOT))
from test_tui_mvp import App, Provider  # noqa: E402


TOKEN = "test_token_0123456789_abcdefghijklmnopqrstuvwxyz"


class JobRestartTests(unittest.TestCase):
    def setUp(self):
        self.provider = Provider()
        self.addCleanup(self.provider.close)
        self.active_faults = set()

    def temp_root(self, prefix):
        root = Path(tempfile.mkdtemp(prefix=prefix))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        return root

    def app(self, root):
        result = App(self, self.provider, root=root)
        self.addCleanup(result.close)
        return result

    def owner(self, profile, session_id, shell_id, job_id, gate, mode):
        env = os.environ.copy()
        env.update({
            "OPENCODE_M3_PROFILE": str(profile),
            "OPENCODE_M3_SESSION_ID": session_id,
            "OPENCODE_M3_SHELL_ID": shell_id,
            "OPENCODE_M3_JOB_ID": job_id,
            "OPENCODE_M3_GATE_DIR": str(gate),
            "OPENCODE_M3_RESTART_MODE": mode,
        })
        process = subprocess.Popen(
            [os.environ["OPENCODE_M3_RESTART_JOB_OWNER"], "--ignored", "--exact",
             "restart_job_owner", "--nocapture"],
            cwd=RUST_ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.addCleanup(self.kill, process)
        return process

    @staticmethod
    def kill(process):
        if process.poll() is None:
            process.send_signal(signal.SIGKILL)
            process.wait(timeout=5)

    def wait_receipt(self, gate, filename, owner=None, predicate=None, timeout=15):
        path = gate / filename
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if owner is not None and owner.poll() is not None:
                self.fail("test owner exited before publishing its public receipt")
            if path.exists():
                value = json.loads(path.read_text())
                if predicate is None or predicate(value):
                    return value
            time.sleep(0.025)
        self.fail(f"owner did not publish {filename} before the deadline")

    def observer(self, profile, job_id):
        result = subprocess.run(
            ["python3", os.environ["OPENCODE_M3_JOB_OBSERVER"], str(profile), job_id],
            cwd=RUST_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, "public Job observer failed")
        return json.loads(result.stdout)

    def wait_observer(self, profile, job_id, predicate, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            value = self.observer(profile, job_id)
            if predicate(value):
                return value
            time.sleep(0.05)
        self.fail("public Job observer did not reach the expected state")

    def set_fault(self, action, profile, notification_id):
        result = subprocess.run(
            ["python3", os.environ["OPENCODE_M3_JOB_ACK_FAULT"], action,
             str(profile), notification_id],
            cwd=RUST_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, "public Job recovery fault operator failed")

    def enable_fault(self, action, profile, notification_id, disable_action):
        key = (profile, notification_id, disable_action)
        self.set_fault(action, profile, notification_id)
        self.active_faults.add(key)
        self.addCleanup(self.disable_fault, key)

    def disable_fault(self, key):
        if key not in self.active_faults:
            return
        profile, notification_id, action = key
        self.set_fault(action, profile, notification_id)
        self.active_faults.remove(key)

    def append_receipt(self, value):
        path = Path(os.environ["OPENCODE_M3_JOB_RESTART_RECEIPTS"])
        self.assertTrue(path.is_absolute(), "receipt path must be absolute and temporary")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as output:
            output.write(json.dumps(value, sort_keys=True) + "\n")

    def begin_profile(self, root):
        app = self.app(root)
        session = app.create()
        app.stop()
        return session["id"], app.db

    def start_server(self, root):
        return self.app(root)

    def create_job(self, root, mode, session_override=None):
        session_id, profile = self.begin_profile(root)
        session_id = session_override or session_id
        shell_id = f"shell-{mode}"
        job_id = f"job-{mode}"
        gate = root / f"gate-{mode}"
        gate.mkdir()
        owner = self.owner(profile, session_id, shell_id, job_id, gate, mode)
        entered = self.wait_receipt(gate, "entered.json", owner)
        registered = self.wait_receipt(gate, "registered.json", owner)
        background = self.wait_receipt(gate, "background.json", owner)
        self.assertEqual(entered["pid"], owner.pid)
        self.assertEqual(entered["jobID"], job_id)
        self.assertEqual(registered["pid"], owner.pid)
        self.assertEqual(registered["jobID"], job_id)
        self.assertEqual(registered["sessionID"], session_id)
        self.assertEqual(registered["shellID"], shell_id)
        self.assertTrue(registered["notificationID"])
        self.assertEqual(background, {
            "id": job_id,
            "notificationID": registered["notificationID"],
            "status": "running",
        })
        durable = self.wait_observer(profile, job_id, lambda value: value.get("found") is True)
        self.assertEqual(durable["jobID"], job_id)
        self.assertEqual(durable["sessionID"], session_id)
        self.assertEqual(durable["shellID"], shell_id)
        self.assertEqual(durable["notificationID"], registered["notificationID"])
        self.assertEqual(durable["status"], "running")
        return session_id, profile, shell_id, job_id, gate, owner, registered["notificationID"], entered

    def release_owner(self, gate):
        (gate / "release.json").write_text("{}")

    def commit_and_kill(self, profile, session_id, shell_id, job_id, gate, owner, notice_id, state, body):
        self.release_owner(gate)
        terminal = self.wait_receipt(gate, "terminal.json", owner)
        durable_receipt = self.wait_receipt(gate, "durable.json", owner)
        self.assertEqual(terminal, {"state": state, "body": body})
        self.assertEqual(durable_receipt["id"], job_id)
        self.assertEqual(durable_receipt["status"], state.capitalize())
        durable = self.wait_observer(profile, job_id, lambda value: value.get("status") == state)
        self.assertEqual(durable["sessionID"], session_id)
        self.assertEqual(durable["shellID"], shell_id)
        self.assertEqual(durable["notificationID"], notice_id)
        self.assertEqual(durable["output"] if state == "completed" else durable.get("error"), body)
        self.assertIsNone(owner.poll())
        self.kill(owner)
        self.assertEqual(owner.returncode, -signal.SIGKILL)
        return terminal

    def inbox(self, app, session_id):
        status, response = app.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        return response["data"]

    @staticmethod
    def shell_text(job_id, state, command, body):
        return f'<shell id="{job_id}" state="{state}" command="{command}">\n{body}\n</shell>'

    def assert_notice(self, item, session_id, job_id, shell_id, notice_id, state, body):
        self.assertEqual(item["id"], notice_id)
        self.assertEqual(item["sessionID"], session_id)
        self.assertEqual(item["type"], "synthetic")
        self.assertIsInstance(item["time"]["created"], (int, float))
        self.assertEqual(item["delivery"], "steer")
        self.assertEqual(item["payload"]["description"], "echo done")
        self.assertEqual(item["payload"]["metadata"], {
            "source": "shell", "jobID": job_id, "shellID": shell_id, "state": state,
        })
        self.assertEqual(item["payload"]["text"], self.shell_text(job_id, state, "echo done", body))

    def assert_messages(self, app, session_id, job_id, shell_id, notice_id, state, body, user_id, user_text):
        status, messages = app.call("GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(status, 200)
        synthetic = [item for item in messages["data"] if item.get("type") == "synthetic"]
        self.assertEqual([item["id"] for item in synthetic], [notice_id])
        notice = synthetic[0]
        self.assertEqual(notice["text"], self.shell_text(job_id, state, "echo done", body))
        self.assertEqual(notice["description"], "echo done")
        self.assertEqual(notice["metadata"], {
            "source": "shell", "jobID": job_id, "shellID": shell_id, "state": state,
        })
        self.assertIsInstance(notice["time"]["created"], (int, float))
        users = [item for item in messages["data"] if item.get("type") == "user"]
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["id"], user_id)
        self.assertEqual(users[0]["text"], user_text)
        return {"synthetic": notice, "user": users[0], "history": messages["data"]}

    def ordinary_prompt_and_idle(self, app, session_id, user_id, user_text):
        watch = app.watch()
        try:
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            status, accepted = app.call("POST", f"/api/session/{session_id}/prompt", {
                "id": user_id, "text": user_text,
            })
            self.assertEqual(status, 200)
            self.assertEqual(accepted["data"]["id"], user_id)
            succeeded = watch.collect(
                lambda event: event.get("type") == "session.execution.succeeded"
                and event.get("data", {}).get("sessionID") == session_id,
                timeout=30,
            )
            self.assertTrue(any(
                event.get("type") == "session.execution.succeeded"
                and event.get("data", {}).get("sessionID") == session_id
                for event in succeeded
            ))
        finally:
            watch.close()
        command_id = f"idle-{user_id}"
        request = Request(
            app.base + "/experimental/m2/command",
            data=json.dumps({"id": command_id, "op": "session.awaitIdle", "sessionID": session_id}).encode(),
            headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=20) as response:
            self.assertEqual(response.status, 200)
            idle = json.loads(response.read())
        self.assertEqual(idle, {"id": command_id, "ok": True, "result": None})

    def conversation_receipt(self, history):
        request_count = len(self.provider.requests)
        self.assertGreater(request_count, 0)
        sequence = []
        message_counts = []
        request_text_truncated = []
        for request in self.provider.requests[:16]:
            messages = request.get("messages", [])
            message_counts.append(len(messages))
            recorded = []
            truncated = False
            for message in messages[:64]:
                content = message.get("content")
                text = content if isinstance(content, str) else json.dumps(content, sort_keys=True)
                truncated = truncated or len(text) > 4096
                recorded.append({"role": message.get("role"), "text": text[:4096]})
            sequence.append(recorded)
            request_text_truncated.append(truncated)
        all_assistants = [
            "".join(part.get("text", "") for part in message.get("content", []))
            for message in history if message.get("type") == "assistant"
        ]
        self.assertTrue(any(all_assistants))
        assistants = [content[:4096] for content in all_assistants[:32]]
        return {
            "providerRequestCount": request_count,
            "providerRequestSequence": sequence,
            "sequenceTruncated": request_count > len(sequence),
            "requestMessageCounts": message_counts,
            "requestMessagesTruncated": [count > 64 for count in message_counts],
            "requestTextTruncated": request_text_truncated,
            "fixtureAssistantContent": assistants,
            "assistantContentTruncated": len(all_assistants) > len(assistants),
            "assistantTextTruncated": any(len(content) > 4096 for content in all_assistants[:32]),
        }

    def cold_restart_after_delivery(self, root, app, session_id, job_id, shell_id,
                                    notice_id, state, body, user_id, user_text, history, request_count):
        app.stop()
        restarted = self.start_server(root)
        self.assertEqual(len(self.provider.requests), request_count)
        status, response = restarted.call("GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(status, 200)
        self.assertEqual(response["data"], history)
        delivered = self.assert_messages(
            restarted, session_id, job_id, shell_id, notice_id, state, body, user_id, user_text
        )
        self.assertEqual(self.inbox(restarted, session_id), [])
        return restarted, delivered

    def deliver_and_capture(self, app, session_id, job_id, shell_id, notice_id, state, body):
        user_id = f"user-{job_id}"
        user_text = f"ordinary-user-{job_id}"
        self.assertEqual(len(self.provider.requests), 0)
        self.ordinary_prompt_and_idle(app, session_id, user_id, user_text)
        delivered = self.assert_messages(
            app, session_id, job_id, shell_id, notice_id, state, body, user_id, user_text
        )
        self.assertEqual(self.inbox(app, session_id), [])
        conversation = self.conversation_receipt(delivered["history"])
        conversation.update({"userID": user_id, "userText": user_text})
        return delivered, conversation

    def deliver_and_cold_restart(self, root, app, session_id, job_id, shell_id,
                                 notice_id, state, body, gate, invocation):
        delivered, conversation = self.deliver_and_capture(
            app, session_id, job_id, shell_id, notice_id, state, body
        )
        user_id, user_text = conversation["userID"], conversation["userText"]
        restarted, persisted = self.cold_restart_after_delivery(
            root, app, session_id, job_id, shell_id, notice_id, state, body,
            user_id, user_text, delivered["history"], conversation["providerRequestCount"],
        )
        self.assertEqual(persisted["history"], delivered["history"])
        self.assertEqual(json.loads((gate / "entered.json").read_text()).get("invocation"), invocation)
        conversation["providerRequestCountAfterRestart"] = len(self.provider.requests)
        conversation["historyUnchangedAfterRestart"] = True
        return restarted, delivered, conversation

    def test_sigkill_running_owner_recovers_cancelled_notice_once(self):
        root = self.temp_root("m3-job-orphan-")
        session_id, profile, shell_id, job_id, gate, owner, notice_id, entered = self.create_job(root, "held")
        observations = set()
        deadline = time.monotonic() + 15
        while len(observations) < 2 and time.monotonic() < deadline:
            value = json.loads((gate / "heartbeat.json").read_text())
            self.assertEqual(value["pid"], owner.pid)
            observations.add(value["heartbeat"])
            time.sleep(0.025)
        self.assertGreaterEqual(len(observations), 2)
        self.assertEqual(self.observer(profile, job_id)["status"], "running")
        self.kill(owner)
        self.assertEqual(owner.returncode, -signal.SIGKILL)

        app = self.start_server(root)
        items = self.inbox(app, session_id)
        self.assertEqual(len(items), 1)
        body = "Command cancelled because the server restarted"
        self.assert_notice(items[0], session_id, job_id, shell_id, notice_id, "cancelled", body)
        app, delivered, conversation = self.deliver_and_cold_restart(
            root, app, session_id, job_id, shell_id, notice_id, "cancelled", body,
            gate, entered["invocation"],
        )
        self.append_receipt({
            "mode": "orphan-held", "jobID": job_id, "sessionID": session_id,
            "notificationID": notice_id, "pid": owner.pid,
            "heartbeatObservationsBeforeSIGKILL": sorted(observations),
            "exitStatus": owner.returncode,
            "pending": {"id": items[0]["id"], "state": items[0]["payload"]["metadata"]["state"]},
            "delivered": {"id": delivered["synthetic"]["id"], "state": delivered["synthetic"]["metadata"]["state"]},
            "prePromptProviderCalls": 0, "deliveredNotificationCount": 1,
            "callbackInvocation": entered["invocation"],
            **conversation,
        })

    def assert_committed_notice(self, mode, state, body):
        root = self.temp_root(f"m3-job-{mode}-")
        session_id, profile, shell_id, job_id, gate, owner, notice_id, entered = self.create_job(root, mode)
        terminal = self.commit_and_kill(profile, session_id, shell_id, job_id, gate,
                                        owner, notice_id, state, body)
        app = self.start_server(root)
        items = self.inbox(app, session_id)
        self.assertEqual(len(items), 1)
        self.assert_notice(items[0], session_id, job_id, shell_id, notice_id, state, body)
        app, delivered, conversation = self.deliver_and_cold_restart(
            root, app, session_id, job_id, shell_id, notice_id, state, body,
            gate, entered["invocation"],
        )
        self.append_receipt({
            "mode": mode, "jobID": job_id, "sessionID": session_id,
            "notificationID": notice_id, "pid": owner.pid, "exitStatus": owner.returncode,
            "terminal": terminal, "delivered": {"id": delivered["synthetic"]["id"], "state": state},
            "prePromptProviderCalls": 0, "deliveredNotificationCount": 1,
            "callbackInvocation": entered["invocation"],
            **conversation,
        })

    def test_committed_completion_survives_restart(self):
        self.assert_committed_notice("completed", "completed", "fixture completed")

    def test_committed_error_survives_restart(self):
        self.assert_committed_notice("error", "error", "fixture error")

    def test_ack_failure_after_delivery_retries_same_notice_once(self):
        root = self.temp_root("m3-job-ack-")
        session_id, profile, shell_id, job_id, gate, owner, notice_id, entered = self.create_job(root, "completed")
        terminal = self.commit_and_kill(profile, session_id, shell_id, job_id, gate,
                                        owner, notice_id, "completed", "fixture completed")
        self.enable_fault("on", profile, notice_id, "off")
        app = self.start_server(root)
        items = self.inbox(app, session_id)
        self.assertEqual(len(items), 1)
        self.assert_notice(items[0], session_id, job_id, shell_id, notice_id, "completed", "fixture completed")
        self.assertEqual(self.provider.requests, [])
        marker = self.wait_observer(profile, job_id, lambda value: value.get("found") is True)
        self.assertEqual(marker["notificationID"], notice_id)
        self.assertEqual(marker["status"], "completed")
        status, history_before_retry = app.call("GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(status, 200)

        app.stop()
        app = self.start_server(root)
        retried = self.inbox(app, session_id)
        self.assertEqual(len(retried), 1)
        self.assertEqual(retried[0], items[0])
        self.assertEqual(self.wait_observer(profile, job_id, lambda value: value.get("found") is True)["notificationID"], notice_id)
        self.assertEqual(self.provider.requests, [])
        status, history_after_retry = app.call("GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(status, 200)
        self.assertEqual(history_after_retry["data"], history_before_retry["data"])

        delivered, conversation = self.deliver_and_capture(
            app, session_id, job_id, shell_id, notice_id, "completed", "fixture completed"
        )
        self.assertEqual(self.inbox(app, session_id), [])
        marker_after_delivery = self.wait_observer(profile, job_id, lambda value: value.get("found") is True)
        self.assertTrue(marker_after_delivery["found"])
        self.assertEqual(marker_after_delivery["notificationID"], notice_id)
        app.stop()
        self.disable_fault((profile, notice_id, "off"))
        app = self.start_server(root)
        self.assertEqual(self.inbox(app, session_id), [])
        delivered_after_restart = self.assert_messages(
            app, session_id, job_id, shell_id, notice_id, "completed", "fixture completed",
            conversation["userID"], conversation["userText"],
        )
        self.assertEqual(delivered_after_restart["history"], delivered["history"])
        self.wait_observer(profile, job_id, lambda value: value.get("found") is False)
        self.assertEqual(len(self.provider.requests), conversation["providerRequestCount"])
        self.assertEqual(json.loads((gate / "entered.json").read_text()).get("invocation"), entered["invocation"])
        conversation["providerRequestCountAfterRestart"] = len(self.provider.requests)
        conversation["historyUnchangedAfterRestart"] = True
        self.append_receipt({
            "mode": "ack-retry-after-delivery", "jobID": job_id, "sessionID": session_id,
            "notificationID": notice_id, "pid": owner.pid, "exitStatus": owner.returncode,
            "terminal": terminal,
            "pendingAcrossAckRestarts": [{"id": item["id"], "state": item["payload"]["metadata"]["state"]}
                                          for item in (items[0], retried[0])],
            "delivered": {"id": delivered["synthetic"]["id"], "state": "completed"},
            "prePromptProviderCalls": 0, "deliveredNotificationCount": 1,
            "callbackInvocation": entered["invocation"],
            **conversation,
        })

    def test_read_only_server_preserves_live_owner(self):
        root = self.temp_root("m3-job-live-")
        session_id, profile, shell_id, job_id, gate, owner, notice_id, entered = self.create_job(root, "held")
        before = self.wait_receipt(gate, "heartbeat.json", owner,
                                   lambda value: value.get("heartbeat", 0) >= 2)
        app = self.start_server(root)
        self.assertEqual(self.inbox(app, session_id), [])
        jobs = self.client_jobs(app, session_id)
        self.assertEqual([item["id"] for item in jobs], [job_id])
        self.assertEqual(jobs[0]["status"], "running")
        after = self.wait_receipt(gate, "heartbeat.json", owner,
                                  lambda value: value.get("heartbeat", 0) > before["heartbeat"])
        self.assertIsNone(owner.poll())
        self.assertEqual(self.observer(profile, job_id)["status"], "running")
        self.assertEqual(self.provider.requests, [])
        self.append_receipt({
            "mode": "live-owner-read-only", "jobID": job_id, "sessionID": session_id,
            "notificationID": notice_id, "pid": owner.pid,
            "ownerAliveAfterRead": owner.poll() is None,
            "heartbeatBefore": before["heartbeat"], "heartbeatAfter": after["heartbeat"],
            "pendingNotificationCount": 0, "prePromptProviderCalls": 0,
            "callbackInvocation": entered["invocation"],
        })

    def test_missing_session_acknowledges_without_notice(self):
        root = self.temp_root("m3-job-missing-session-")
        real_session, profile = self.begin_profile(root)
        missing_session = f"missing-{real_session}"
        shell_id, job_id = "shell-missing", "job-missing-session"
        gate = root / "gate-missing"
        gate.mkdir()
        owner = self.owner(profile, missing_session, shell_id, job_id, gate, "completed")
        entered = self.wait_receipt(gate, "entered.json", owner)
        registered = self.wait_receipt(gate, "registered.json", owner)
        self.wait_receipt(gate, "background.json", owner)
        running = self.wait_observer(profile, job_id, lambda value: value.get("found") is True)
        self.assertEqual(running["status"], "running")
        self.assertEqual(running["notificationID"], registered["notificationID"])
        self.release_owner(gate)
        self.wait_receipt(gate, "terminal.json", owner)
        self.wait_receipt(gate, "durable.json", owner)
        self.assertEqual(self.wait_observer(
            profile, job_id, lambda value: value.get("status") == "completed"
        )["status"], "completed")
        self.kill(owner)
        self.assertEqual(owner.returncode, -signal.SIGKILL)
        app = self.start_server(root)
        self.wait_observer(profile, job_id, lambda value: value == {"found": False})
        status, _ = app.call("GET", f"/api/session/{missing_session}/inbox")
        self.assertEqual(status, 404)
        self.assertEqual(self.inbox(app, real_session), [])
        self.assertEqual(self.provider.requests, [])
        self.append_receipt({
            "mode": "missing-session", "jobID": job_id, "sessionID": missing_session,
            "notificationID": registered["notificationID"], "pid": owner.pid,
            "exitStatus": owner.returncode, "noticeCount": 0, "deliveredNotificationCount": 0,
            "prePromptProviderCalls": 0,
            "realSessionID": real_session, "callbackInvocation": entered["invocation"],
        })

    def test_foreign_user_collision_retains_user_and_job_marker(self):
        root = self.temp_root("m3-job-foreign-user-")
        session_id, profile, shell_id, job_id, gate, owner, notice_id, entered = self.create_job(root, "held")
        app = self.start_server(root)
        status, _ = app.call("POST", f"/api/session/{session_id}/prompt", {
            "id": notice_id,
            "text": "foreign-user-sentinel",
            "metadata": {"source": "foreign-test"},
            "delivery": "queue",
            "resume": False,
        })
        self.assertEqual(status, 200)
        items = self.inbox(app, session_id)
        self.assertEqual(len(items), 1)
        user = items[0]
        self.assertEqual(user["id"], notice_id)
        self.assertEqual(user["sessionID"], session_id)
        self.assertEqual(user["type"], "user")
        self.assertIsInstance(user["time"]["created"], (int, float))
        self.assertEqual(user["payload"], {"text": "foreign-user-sentinel", "metadata": {"source": "foreign-test"}})
        self.assertEqual(user["delivery"], "queue")
        app.stop()
        self.kill(owner)
        self.assertEqual(owner.returncode, -signal.SIGKILL)
        app = self.start_server(root)
        reopened = self.inbox(app, session_id)
        self.assertEqual(reopened, [user])
        retained = self.wait_observer(
            profile, job_id, lambda value: value.get("notificationID") == notice_id
        )
        self.assertEqual(retained["notificationID"], notice_id)
        self.assertEqual(self.provider.requests, [])
        self.append_receipt({
            "mode": "foreign-user-collision", "jobID": job_id, "sessionID": session_id,
            "notificationID": notice_id, "pid": owner.pid, "exitStatus": owner.returncode,
            "retainedUser": {"id": reopened[0]["id"], "text": reopened[0]["payload"]["text"]},
            "markerRetained": True, "prePromptProviderCalls": 0,
            "callbackInvocation": entered["invocation"],
        })

    def test_admission_failure_preserves_marker_until_retry(self):
        root = self.temp_root("m3-job-admission-failure-")
        session_id, profile, shell_id, job_id, gate, owner, notice_id, entered = self.create_job(root, "held")
        heartbeat = self.wait_receipt(gate, "heartbeat.json", owner,
                                      lambda value: value.get("heartbeat", 0) >= 2)
        self.assertEqual(self.wait_observer(
            profile, job_id, lambda value: value.get("status") == "running"
        )["status"], "running")
        self.kill(owner)
        self.assertEqual(owner.returncode, -signal.SIGKILL)
        self.enable_fault("admit-on", profile, notice_id, "admit-off")
        app = self.start_server(root)
        self.assertEqual(self.inbox(app, session_id), [])
        retained = self.wait_observer(
            profile, job_id, lambda value: value.get("status") == "cancelled"
        )
        self.assertTrue(retained["found"])
        self.assertEqual(retained["notificationID"], notice_id)
        self.assertEqual(retained["status"], "cancelled")
        app.stop()
        self.disable_fault((profile, notice_id, "admit-off"))
        app = self.start_server(root)
        items = self.inbox(app, session_id)
        self.assertEqual(len(items), 1)
        self.assert_notice(items[0], session_id, job_id, shell_id, notice_id,
                           "cancelled", "Command cancelled because the server restarted")
        self.assertFalse(self.observer(profile, job_id)["found"])
        self.assertEqual(self.provider.requests, [])
        self.append_receipt({
            "mode": "admission-failure-retry", "jobID": job_id, "sessionID": session_id,
            "notificationID": notice_id, "pid": owner.pid, "exitStatus": owner.returncode,
            "markerRetainedAfterFailure": retained["found"],
            "admittedAfterRetry": {"id": items[0]["id"], "state": "cancelled"},
            "heartbeatBeforeSIGKILL": heartbeat["heartbeat"],
            "prePromptProviderCalls": 0, "callbackInvocation": entered["invocation"],
        })

    def client_jobs(self, app, session_id):
        env = os.environ.copy()
        env.update({
            "OPENCODE_M3_CLIENT_ENTRY": os.environ["OPENCODE_M3_CLIENT_ENTRY"],
            "OPENCODE_M3_CLIENT_BASE": app.base,
            "OPENCODE_M3_CLIENT_SESSION": session_id,
            "OPENCODE_M3_CLIENT_TOKEN": TOKEN,
        })
        script = """
const { OpenCode } = await import(process.env.OPENCODE_M3_CLIENT_ENTRY)
const token = Buffer.from(`opencode:${process.env.OPENCODE_M3_CLIENT_TOKEN}`).toString('base64')
const client = OpenCode.make({
  baseUrl: process.env.OPENCODE_M3_CLIENT_BASE,
  headers: { Authorization: `Basic ${token}` },
})
const result = await client.experimental.job.list({
  sessionID: process.env.OPENCODE_M3_CLIENT_SESSION,
  kind: 'shell',
  status: 'running',
})
process.stdout.write(JSON.stringify(result))
"""
        result = subprocess.run([os.environ["OPENCODE_BUN"], "-e", script], cwd=RUST_ROOT,
                                env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, "unchanged public client job list call failed")
        return json.loads(result.stdout)


if __name__ == "__main__":
    unittest.main()
