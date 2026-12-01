"""Public replay ownership checks for closed Rust session profiles."""

import base64
import importlib.util
import json
import os
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


E2E_ROOT = Path(__file__).resolve().parents[2]
RUST_ROOT = E2E_ROOT.parent
sys.path.insert(0, str(E2E_ROOT))

TOKEN = "test_token_0123456789_abcdefghijklmnopqrstuvwxyz"
BIN = os.environ.get("OPENCODE_RUST_BIN", str(RUST_ROOT / "target/release/opencode-rust"))
BUN = os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun")
BRIDGE = os.environ.get("OPENCODE_BRIDGE_HOST", str(RUST_ROOT / "bridge-host/main.ts"))

from test_tui_mvp import App, EventWatch, Provider  # noqa: E402

os.environ.setdefault("OPENCODE_RUST_BIN", BIN)
os.environ.setdefault("OPENCODE_BUN", BUN)
os.environ.setdefault("OPENCODE_BRIDGE_HOST", BRIDGE)
import test_m3a_recovery  # noqa: E402

JOB_RESTART_PATH = E2E_ROOT / "tests/m3-job-restart/test_job_restart.py"
JOB_RESTART_SPEC = importlib.util.spec_from_file_location("m3_job_restart_public_tests", JOB_RESTART_PATH)
JOB_RESTART = importlib.util.module_from_spec(JOB_RESTART_SPEC)
JOB_RESTART_SPEC.loader.exec_module(JOB_RESTART)


class PublicServer:
    def __init__(self, root, db, directory, provider, binary=BIN, bridge=BRIDGE):
        self.root = Path(root)
        self.db = Path(db)
        self.directory = Path(directory)
        self.provider = provider
        self.env = os.environ.copy()
        self.env.update({
            "OPENCODE_RUST_HTTP_TOKEN": TOKEN,
            "OPENCODE_TEST_HOME": str(self.root / "home"),
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_DATA_HOME": str(self.root / "data"),
            "XDG_STATE_HOME": str(self.root / "state"),
        })
        self.env.pop("OPENROUTER_API_KEY", None)
        command = [binary, "serve", "--db", str(self.db), "--directory", str(self.directory),
                   "--base-url", provider.url, "--model", "fixture", "--bun", BUN,
                   "--host", bridge, "--port", "0", "--timeout-ms", "15000",
                   "--max-steps", "1", "--tool-policy", "none", "--tui-compat", "on"]
        self.process = subprocess.Popen(command, cwd=RUST_ROOT, env=self.env,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        text=False, bufsize=0, start_new_session=True)
        selector = selectors.DefaultSelector()
        output = bytearray()
        try:
            os.set_blocking(self.process.stdout.fileno(), False)
            selector.register(self.process.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    raise AssertionError("public server exited before ready response")
                if not selector.select(min(0.2, max(0.0, deadline - time.monotonic()))):
                    continue
                try:
                    chunk = os.read(self.process.stdout.fileno(), 4096)
                except BlockingIOError:
                    continue
                if not chunk:
                    raise AssertionError("public server output closed before ready response")
                output.extend(chunk)
                if b"\n" not in output:
                    continue
                line, _trailing = output.split(b"\n", 1)
                try:
                    frame = json.loads(line.decode("utf-8"))
                except (ValueError, UnicodeDecodeError) as error:
                    raise AssertionError("public server emitted an invalid ready response") from error
                if frame.get("event") != "ready" or not frame.get("url", "").startswith("http://127.0.0.1:"):
                    raise AssertionError("public server did not provide a loopback ready response")
                self.base = frame["url"].rstrip("/")
                return
            raise AssertionError("public server did not become ready within 30 seconds")
        except BaseException:
            try:
                self.stop_process()
            except Exception:
                pass
            raise
        finally:
            selector.close()

    def stop_process(self):
        if self.process.poll() is None:
            try:
                self.process.terminate()
            except ProcessLookupError:
                pass
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        if self.process.stdout is not None:
            self.process.stdout.close()

    def call(self, method, path, data=None, bearer=False):
        token = "Bearer " + TOKEN if bearer else "Basic " + base64.b64encode(("opencode:" + TOKEN).encode()).decode()
        headers = {"Authorization": token}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(self.base + path, data=None if data is None else json.dumps(data).encode(),
                          headers=headers, method=method)
        try:
            with urlopen(request, timeout=8) as response:
                body = response.read()
                return response.status, json.loads(body) if body else None
        except HTTPError as error:
            body = error.read()
            try:
                value = json.loads(body)
            except (ValueError, UnicodeDecodeError):
                value = body.decode("utf-8", "replace")
            return error.code, value

    def watch(self):
        return EventWatch(self.base)

    def log(self, session_id):
        request = Request(
            self.base + f"/api/experimental/session/{session_id}/log?follow=false",
            headers={"Authorization": "Basic " + base64.b64encode(("opencode:" + TOKEN).encode()).decode(),
                     "Accept": "text/event-stream"},
        )
        with urlopen(request, timeout=10) as response:
            raw = response.read().decode("utf-8", "replace")
        records = []
        markers = 0
        event_name = None
        data_lines = []
        for line in raw.splitlines() + [""]:
            if line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
            elif not line:
                if data_lines:
                    value = json.loads("\n".join(data_lines))
                    if event_name == "log.synced" or value.get("type") == "log.synced":
                        markers += 1
                    elif value.get("durable"):
                        records.append(value)
                event_name = None
                data_lines = []
        if markers != 1:
            raise AssertionError("public log did not contain exactly one sync marker")
        return records

    def stop(self):
        if self.process.poll() is None:
            try:
                self.call("POST", "/experimental/m2/command", {"id": "close", "op": "close"}, bearer=True)
                self.process.wait(timeout=5)
            except Exception:
                self.stop_process()
        if self.process.stdout is not None and not self.process.stdout.closed:
            self.process.stdout.close()


def copy_profile(source, target):
    shutil.copytree(source, target)


def item_record(records, item_id):
    matches = [record for record in records if item_id in json.dumps(record.get("data", {}), sort_keys=True)]
    if len(matches) != 1:
        raise AssertionError("public log did not contain exactly one matching admission")
    return matches[0]


def latest_seq(records, session_id):
    values = [record["durable"]["seq"] for record in records
              if record["durable"]["aggregateID"] == session_id]
    if not values:
        raise AssertionError("public log had no durable events for Session")
    return max(values)


def run_owner(operation):
    executable = os.environ["OPENCODE_M3_REPLAY_OWNER"]
    with tempfile.TemporaryDirectory(prefix="m3-replay-operation-") as temporary:
        operation_path = Path(temporary) / "operation.json"
        result_path = operation_path.with_suffix(".result.json")
        operation_path.write_text(json.dumps(operation), encoding="utf-8")
        env = os.environ.copy()
        env["OPENCODE_M3_REPLAY_OPERATION"] = str(operation_path)
        result = subprocess.run([executable, "--ignored", "--exact", "m3_replay_owner_driver", "--nocapture"],
                                cwd=RUST_ROOT, env=env, capture_output=True, text=True, timeout=30)
        if result.returncode != 0 or not result_path.exists():
            raise AssertionError("public replay owner operation did not return a result")
        return json.loads(result_path.read_text(encoding="utf-8"))


def replay_action(record, owner, strict=False):
    return {"op": "replay", "event": record, "ownerID": owner, "strictOwner": strict}


def assert_result(test, result, expected):
    test.assertEqual(len(result), 1)
    test.assertIn(expected, result[0]["result"])


def event_item_ids(inbox):
    return {item["id"] for item in inbox}


class ReplayOwnershipTests(unittest.TestCase):
    def public_server(self, *args, **kwargs):
        server = PublicServer(*args, **kwargs)
        self.addCleanup(server.stop)
        return server

    def temp_root(self, prefix):
        path = Path(tempfile.mkdtemp(prefix=prefix))
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path

    def test_native_suffix_ownership_and_public_projection(self):
        root = self.temp_root("m3-replay-")
        project = root / "project"
        project.mkdir()
        provider = Provider()
        self.addCleanup(provider.close)

        server = self.public_server(root, root / "db.sqlite", project, provider)
        status, created = server.call("POST", "/api/session", {"location": {"directory": str(project)}})
        self.assertEqual(status, 200)
        session_id = created["data"]["id"]
        status, admitted = server.call("POST", f"/api/session/{session_id}/prompt", {
            "id": "prefix-pending", "text": "prefix pending", "metadata": {"case": "prefix"},
            "delivery": "queue", "resume": False,
        })
        self.assertEqual(status, 200)
        self.assertEqual(admitted["data"]["id"], "prefix-pending")
        prefix = server.log(session_id)
        prefix_watermark = latest_seq(prefix, session_id)
        prefix_event = item_record(prefix, "prefix-pending")
        server.stop()

        source = root.parent / (root.name + "-source")
        target = root.parent / (root.name + "-target")
        branch = root.parent / (root.name + "-branch")
        self.addCleanup(shutil.rmtree, source, ignore_errors=True)
        self.addCleanup(shutil.rmtree, target, ignore_errors=True)
        self.addCleanup(shutil.rmtree, branch, ignore_errors=True)
        copy_profile(root, source)
        copy_profile(root, target)
        copy_profile(root, branch)

        agent = test_m3a_recovery.Agent(source, provider, "--restart-recovery", "managed", directory=str(project),
                                        base_url=provider.url, timeout_ms="15000")
        self.addCleanup(agent.kill)
        for item_id, text in (("native-next-one", "native next one"), ("native-next-two", "native next two")):
            frame = agent.command({"id": "enqueue-" + item_id, "op": "session.enqueue",
                                  "sessionID": session_id, "itemID": item_id, "text": text})
            self.assertTrue(frame.get("ok"))
        agent.command({"id": "close", "op": "close"})
        self.assertEqual(agent.wait_exit(timeout=10), 0)

        source_server = self.public_server(source, source / "db.sqlite", project, provider)
        source_log = source_server.log(session_id)
        source_server.stop()
        suffix = [item_record(source_log, item_id) for item_id in ("native-next-one", "native-next-two")]
        self.assertEqual([record["durable"]["seq"] for record in suffix],
                         [prefix_watermark + 1, prefix_watermark + 2])
        self.assertEqual(len({record["id"] for record in suffix}), 2)

        prefix_results = run_owner({"db": str(target / "db.sqlite"), "actions": [
            replay_action(prefix_event, "owner-A"),
            replay_action(prefix_event, "owner-B", strict=True),
        ]})
        self.assertEqual(prefix_results[0]["result"], "ok")
        self.assertIn("OwnerConflict", prefix_results[1]["result"])

        target_server = self.public_server(target, target / "db.sqlite", project, provider)
        before = target_server.log(session_id)
        self.assertEqual(before, prefix)
        status, inbox = target_server.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(event_item_ids(inbox["data"]), {"prefix-pending"})
        target_server.stop()

        assert_result(self, run_owner({"db": str(target / "db.sqlite"), "actions": [
            replay_action(suffix[0], "owner-B", strict=False),
        ]}), "ok")
        target_server = self.public_server(target, target / "db.sqlite", project, provider)
        self.assertEqual(target_server.log(session_id), prefix)
        status, unchanged = target_server.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(event_item_ids(unchanged["data"]), {"prefix-pending"})
        target_server.stop()

        mutated = json.loads(json.dumps(suffix[0]))
        mutated["id"] += "-divergent"
        output = run_owner({"db": str(target / "db.sqlite"), "actions": [
            replay_action(suffix[0], "owner-A", strict=True),
            replay_action(suffix[1], "owner-A", strict=True),
            replay_action(prefix_event, "owner-B", strict=True),
            replay_action(mutated, "owner-A", strict=True),
        ]})
        self.assertEqual([item["result"] for item in output[:2]], ["ok", "ok"])
        self.assertIn("OwnerConflict", output[2]["result"])
        self.assertIn("DivergentReplay", output[3]["result"])

        target_server = self.public_server(target, target / "db.sqlite", project, provider)
        applied_log = target_server.log(session_id)
        self.assertEqual([item["id"] for item in applied_log],
                         [item["id"] for item in prefix] + [item["id"] for item in suffix])
        self.assertNotIn(mutated["id"], [item["id"] for item in applied_log])
        status, inbox = target_server.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(event_item_ids(inbox["data"]),
                         {"prefix-pending", "native-next-one", "native-next-two"})
        status, normal = target_server.call("POST", f"/api/session/{session_id}/prompt", {
            "id": "normal-after-replay", "text": "ordinary admission", "metadata": {"case": "normal"},
            "delivery": "queue", "resume": False,
        })
        self.assertEqual(status, 200)
        self.assertEqual(normal["data"]["id"], "normal-after-replay")
        self.assertEqual(provider.requests, [])
        target_server.stop()

        assert_result(self, run_owner({"db": str(branch / "db.sqlite"), "actions": [
            replay_action(prefix_event, "owner-A"),
        ]}), "ok")
        branch_server = self.public_server(branch, branch / "db.sqlite", project, provider)
        self.assertEqual(branch_server.log(session_id), prefix)
        status, branch_inbox = branch_server.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(event_item_ids(branch_inbox["data"]), {"prefix-pending"})
        branch_server.stop()

        assert_result(self, run_owner({"db": str(branch / "db.sqlite"), "actions": [
            {"op": "claim", "sessionID": session_id, "ownerID": "owner-B"},
        ]}), "ok")
        branch_server = self.public_server(branch, branch / "db.sqlite", project, provider)
        self.assertEqual(branch_server.log(session_id), prefix)
        status, branch_inbox = branch_server.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(event_item_ids(branch_inbox["data"]), {"prefix-pending"})
        branch_server.stop()

        gap = run_owner({"db": str(branch / "db.sqlite"), "actions": [
            replay_action(suffix[1], "owner-B", strict=True),
        ]})
        assert_result(self, gap, "SequenceConflict")
        branch_server = self.public_server(branch, branch / "db.sqlite", project, provider)
        self.assertEqual(branch_server.log(session_id), prefix)
        status, branch_inbox = branch_server.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(event_item_ids(branch_inbox["data"]), {"prefix-pending"})
        branch_server.stop()

        rejected = run_owner({"db": str(branch / "db.sqlite"), "actions": [
            replay_action(suffix[0], "owner-A", strict=True),
        ]})
        assert_result(self, rejected, "OwnerConflict")
        accepted = run_owner({"db": str(branch / "db.sqlite"), "actions": [
            replay_action(suffix[0], "owner-B", strict=True),
            replay_action(suffix[1], "owner-B", strict=True),
        ]})
        self.assertEqual([item["result"] for item in accepted], ["ok", "ok"])
        branch_server = self.public_server(branch, branch / "db.sqlite", project, provider)
        self.assertEqual([item["durable"]["seq"] for item in branch_server.log(session_id)][-2:],
                         [prefix_watermark + 1, prefix_watermark + 2])
        branch_server.stop()
        self.assertEqual(provider.requests, [])

    def test_job_notice_exact_duplicate_preserves_public_identity(self):
        helper = JOB_RESTART.JobRestartTests()
        helper.setUp()
        self.addCleanup(helper.doCleanups)
        root = helper.temp_root("m3-replay-job-")
        session_id, profile, shell_id, job_id, gate, owner, notice_id, _entered = helper.create_job(root, "completed")
        helper.commit_and_kill(profile, session_id, shell_id, job_id, gate, owner, notice_id,
                               "completed", "fixture completed")
        app = helper.start_server(root)
        items = helper.inbox(app, session_id)
        self.assertEqual(len(items), 1)
        helper.assert_notice(items[0], session_id, job_id, shell_id, notice_id, "completed", "fixture completed")
        source_log = app_log(app.base, session_id)
        notice_event = item_record(source_log, notice_id)
        app.stop()

        target = root.parent / (root.name + "-target")
        self.addCleanup(shutil.rmtree, target, ignore_errors=True)
        copy_profile(root, target)
        output = run_owner({"db": str(target / "state.db"), "actions": [
            replay_action(notice_event, "job-notice-owner"),
        ]})
        assert_result(self, output, "ok")

        server = self.public_server(target, target / "state.db", root / "project", helper.provider)
        status, after = server.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        matching = [item for item in after["data"] if item.get("id") == notice_id]
        self.assertEqual(matching, [items[0]])
        log = server.log(session_id)
        self.assertEqual(sum(item["id"] == notice_event["id"] for item in log), 1)
        self.assertEqual(helper.provider.requests, [])
        server.stop()

    def test_native_delivery_replay_creates_one_public_user_projection(self):
        root = self.temp_root("m3-replay-delivery-")
        project = root / "project"
        project.mkdir()
        provider = Provider()
        self.addCleanup(provider.close)
        server = self.public_server(root, root / "db.sqlite", project, provider)
        status, created = server.call("POST", "/api/session", {"location": {"directory": str(project)}})
        self.assertEqual(status, 200)
        session_id = created["data"]["id"]
        item_id = "delivery-user"
        text = "real delivered User text"
        metadata = {"origin": "native-resume-fixture"}
        status, accepted = server.call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id, "text": text, "metadata": metadata,
            "delivery": "queue", "resume": False,
        })
        self.assertEqual(status, 200)
        self.assertEqual(accepted["data"]["id"], item_id)
        prefix = server.log(session_id)
        watermark = latest_seq(prefix, session_id)
        server.stop()

        source = root.parent / (root.name + "-source")
        target = root.parent / (root.name + "-target")
        self.addCleanup(shutil.rmtree, source, ignore_errors=True)
        self.addCleanup(shutil.rmtree, target, ignore_errors=True)
        copy_profile(root, source)
        copy_profile(root, target)
        provider.mode = "hold"
        source_server = self.public_server(source, source / "db.sqlite", project, provider)
        status, pending = source_server.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(event_item_ids(pending["data"]), {item_id})
        watch = source_server.watch()
        self.addCleanup(watch.close)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        provider_failures = []

        def finish_provider_request():
            request = None
            try:
                if not provider.partial.wait(12):
                    raise AssertionError("controlled provider did not receive the resumed User")
                request = provider.requests[-1]
                if not any(message.get("role") == "user" and text in str(message.get("content"))
                           for message in request["messages"]):
                    raise AssertionError("controlled provider received a different User")
            except BaseException as error:
                provider_failures.append(error)
            finally:
                provider.release.set()

        provider_worker = threading.Thread(target=finish_provider_request, daemon=True)
        provider_worker.start()
        resume_status, resume_result = source_server.call(
            "POST", "/experimental/m2/command",
            {"id": "resume", "op": "session.resume", "sessionID": session_id}, bearer=True,
        )
        provider_worker.join(timeout=15)
        self.assertFalse(provider_worker.is_alive(), "controlled provider worker did not finish before deadline")
        if provider_failures:
            raise provider_failures[0]
        self.assertEqual(resume_status, 200)
        self.assertTrue(resume_result["ok"], "session.resume command was not acknowledged")
        terminal_events = watch.collect(
            lambda event: event.get("type") == "session.execution.succeeded", timeout=10,
        )
        terminal = [event for event in terminal_events if event.get("type") == "session.execution.succeeded"]
        self.assertTrue(terminal, "resumed Session had no successful terminal event")
        terminal_session = terminal[-1].get("sessionID", terminal[-1].get("data", {}).get("sessionID"))
        if terminal_session is not None:
            self.assertEqual(terminal_session, session_id)
        idle_status, idle = source_server.call(
            "POST", "/experimental/m2/command",
            {"id": "await-idle", "op": "session.awaitIdle", "sessionID": session_id}, bearer=True,
        )
        self.assertEqual(idle_status, 200)
        self.assertTrue(idle["ok"], "session.awaitIdle did not complete successfully")

        source_status, source_page = source_server.call(
            "GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(source_status, 200)
        source_users = [item for item in source_page["data"] if item.get("type") == "user"]
        source_assistants = [item for item in source_page["data"] if item.get("type") == "assistant"]
        self.assertEqual(len(source_users), 1)
        self.assertEqual(source_users[0]["id"], item_id)
        self.assertEqual(source_users[0]["text"], text)
        self.assertEqual(source_users[0]["metadata"], metadata)
        self.assertTrue(source_assistants, "source delivery did not produce visible assistant history")
        source_log = source_server.log(session_id)
        delivered = [record for record in source_log
                     if record.get("type") == "session.inbox.delivered"
                     and item_id in json.dumps(record.get("data", {}), sort_keys=True)]
        self.assertEqual(len(delivered), 1)
        delivery_event = delivered[0]
        if delivery_event["durable"]["seq"] != watermark + 1:
            self.fail("native Delivered event was not the strict next sequence; source sequence was preserved")
        source_status, source_page = source_server.call(
            "GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(source_status, 200)
        source_user = next(item for item in source_page["data"] if item.get("id") == item_id)
        source_server.stop()

        output = run_owner({"db": str(target / "db.sqlite"), "actions": [
            replay_action(delivery_event, "delivery-owner", strict=True),
        ]})
        assert_result(self, output, "ok")
        target_server = self.public_server(target, target / "db.sqlite", project, provider)
        status, target_inbox = target_server.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(target_inbox["data"], [])
        status, target_page = target_server.call("GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(status, 200)
        users = [item for item in target_page["data"] if item.get("type") == "user"]
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["id"], item_id)
        self.assertEqual(users[0]["text"], text)
        self.assertEqual(users[0]["metadata"], metadata)
        self.assertEqual(users[0]["time"]["created"], delivery_event["created"])
        self.assertEqual(users[0], source_user)
        self.assertEqual(len(provider.requests), 1)
        target_server.stop()

    def test_existing_execution_claim_survives_replay_and_claim(self):
        root = self.temp_root("m3-replay-execution-")
        project = root / "project"
        project.mkdir()
        provider = test_m3a_recovery.Provider()
        self.addCleanup(provider.close)
        server = self.public_server(root, root / "db.sqlite", project, provider)
        status, created = server.call("POST", "/api/session", {"location": {"directory": str(project)}})
        self.assertEqual(status, 200)
        session_id = created["data"]["id"]
        status, admitted = server.call("POST", f"/api/session/{session_id}/prompt", {
            "id": "claimed-prompt", "text": "held execution", "metadata": {},
            "delivery": "queue", "resume": False,
        })
        self.assertEqual(status, 200)
        prompt_record = item_record(server.log(session_id), "claimed-prompt")
        server.stop()

        owner = test_m3a_recovery.Agent(root, provider, "--restart-recovery", "managed", directory=str(project),
                                        base_url=provider.url, timeout_ms="15000")
        self.addCleanup(owner.kill)
        self.assertTrue(owner.command({"id": "drain", "op": "session.drain", "sessionID": session_id,
                                      "maxItems": 1})["ok"])
        held = provider.next_request(timeout=10)
        owner.kill()
        self.assertEqual(owner.proc.returncode, -signal.SIGKILL)
        before = claim_receipt(root / "db.sqlite", session_id)
        self.assertTrue(before["present"])

        result = run_owner({"db": str(root / "db.sqlite"), "actions": [
            {"op": "claim", "sessionID": session_id, "ownerID": "independent-library-owner"},
            replay_action(prompt_record, "independent-library-owner"),
        ]})
        self.assertEqual([item["result"] for item in result], ["ok", "ok"])
        after = claim_receipt(root / "db.sqlite", session_id)
        self.assertEqual(after, before)
        self.assertTrue(after["present"])
        self.assertEqual(provider.request_count, 1)
        provider.release(held)

    def test_legacy_delivered_prompt_replay_preserves_history(self):
        root = self.temp_root("m3-replay-legacy-")
        project = root / "project"
        project.mkdir()
        provider = Provider()
        self.addCleanup(provider.close)
        old_binary = os.environ["OPENCODE_M3_REPLAY_OLD_BIN"]
        old_bridge = os.environ["OPENCODE_M3_REPLAY_OLD_HOST"]
        previous_binary = os.environ.get("OPENCODE_RUST_BIN")
        previous_bridge = os.environ.get("OPENCODE_BRIDGE_HOST")
        os.environ["OPENCODE_RUST_BIN"] = old_binary
        os.environ["OPENCODE_BRIDGE_HOST"] = old_bridge
        try:
            old = App(self, provider, root=root)
        finally:
            if previous_binary is None:
                os.environ.pop("OPENCODE_RUST_BIN", None)
            else:
                os.environ["OPENCODE_RUST_BIN"] = previous_binary
            if previous_bridge is None:
                os.environ.pop("OPENCODE_BRIDGE_HOST", None)
            else:
                os.environ["OPENCODE_BRIDGE_HOST"] = previous_bridge
        self.addCleanup(old.close)
        provider.mode = "hold"
        session_id = old.create()["id"]
        watch = old.watch()
        self.addCleanup(watch.close)
        watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
        item_id = "legacy-delivered-user"
        status, accepted = old.call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id, "text": "legacy user history", "resume": True,
        })
        self.assertEqual(status, 200)
        self.assertEqual(accepted["data"]["id"], item_id)
        self.assertTrue(provider.partial.wait(5), "legacy prompt did not reach the controlled provider")
        self.assertEqual(len(provider.requests), 1)
        self.assertTrue(any(message.get("role") == "user" and "legacy user history" in str(message.get("content"))
                            for message in provider.requests[0]["messages"]))
        provider.release.set()
        terminal_events = watch.collect(
            lambda event: event.get("type") == "session.execution.succeeded", timeout=10,
        )
        terminal = [event for event in terminal_events if event.get("type") == "session.execution.succeeded"]
        self.assertTrue(terminal, "legacy prompt had no correlated successful terminal")
        terminal_session = terminal[-1].get("sessionID", terminal[-1].get("data", {}).get("sessionID"))
        if terminal_session is not None:
            self.assertEqual(terminal_session, session_id)
        terminal_item = terminal[-1].get("itemID", terminal[-1].get("data", {}).get("itemID"))
        if terminal_item is not None:
            self.assertEqual(terminal_item, item_id)
        status, legacy_history = old.call("GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(status, 200)
        legacy_users = [item for item in legacy_history["data"] if item.get("type") == "user"]
        self.assertEqual([item["id"] for item in legacy_users], [item_id])
        status, legacy_inbox = old.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(legacy_inbox["data"], [])
        watch.close()
        old.stop()

        current = self.public_server(root, root / "state.db", project, provider)
        current_log = current.log(session_id)
        legacy_event = item_record(current_log, item_id)
        status, current_history = current.call("GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(status, 200)
        self.assertEqual(current_history["data"], legacy_history["data"])
        status, current_inbox = current.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(current_inbox["data"], [])
        current.stop()

        output = run_owner({"db": str(root / "state.db"), "actions": [
            replay_action(legacy_event, "legacy-replay-owner"),
        ]})
        assert_result(self, output, "ok")
        current = self.public_server(root, root / "state.db", project, provider)
        status, after_history = current.call("GET", f"/api/session/{session_id}/message?limit=100&order=asc")
        self.assertEqual(status, 200)
        self.assertEqual(after_history["data"], legacy_history["data"])
        status, after_inbox = current.call("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual(status, 200)
        self.assertEqual(after_inbox["data"], [])
        self.assertEqual(len(provider.requests), 1)
        current.stop()


def app_log(base, session_id):
    request = Request(
        base + f"/api/experimental/session/{session_id}/log?follow=false",
        headers={"Authorization": "Basic " + base64.b64encode(("opencode:" + TOKEN).encode()).decode(),
                 "Accept": "text/event-stream"},
    )
    with urlopen(request, timeout=10) as response:
        raw = response.read().decode("utf-8", "replace")
    records = []
    markers = 0
    name = None
    data = []
    for line in raw.splitlines() + [""]:
        if line.startswith("event:"):
            name = line[6:].strip()
        elif line.startswith("data:"):
            data.append(line[5:].strip())
        elif not line:
            if data:
                value = json.loads("\n".join(data))
                if name == "log.synced" or value.get("type") == "log.synced":
                    markers += 1
                elif value.get("durable"):
                    records.append(value)
            name = None
            data = []
    if markers != 1:
        raise AssertionError("public log did not contain exactly one sync marker")
    return records


def claim_receipt(db, session_id):
    result = subprocess.run(["python3", os.environ["OPENCODE_M3_REPLAY_CLAIM_RECEIPT"],
                             str(db.resolve()), session_id], cwd=RUST_ROOT,
                            capture_output=True, text=True, timeout=10)
    if result.returncode != 0:
        raise AssertionError("public execution-claim receipt failed")
    value = json.loads(result.stdout)
    if value.get("sessionID") != session_id:
        raise AssertionError("execution-claim receipt was not for the selected Session")
    return value


if __name__ == "__main__":
    unittest.main()
