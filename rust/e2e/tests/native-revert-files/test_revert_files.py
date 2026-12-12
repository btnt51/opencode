"""Public JSONL coverage for staged Git-file restoration."""

from __future__ import annotations

import hashlib
import http.server
import importlib.util
import json
import os
import subprocess
import threading
import time
import unittest
from pathlib import Path


CALL_ID = "call-revert-files-write"
ORIGINAL_BYTES = b"one\n"
WRITTEN_BYTES = b"two\n"
UNRELATED_BYTES = b"local-unrelated\n"


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_revert_files_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


class _Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        self.active_handlers = 0
        super().__init__(("127.0.0.1", 0), _ProviderHandler)


class _ProviderHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        return

    def do_POST(self):
        with self.server.lock:
            self.server.active_handlers += 1
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            messages = body.get("messages", [])
            latest_user = next((message.get("content", "") for message in reversed(messages) if message.get("role") == "user"), "")
            continuation = any(message.get("role") == "tool" for message in messages)
            with self.server.lock:
                self.server.requests.append({"path": self.path, "model": body.get("model"), "latestUser": latest_user})
            if latest_user == "RESTORE_NEXT":
                delta = {"role": "assistant", "content": "RESTORE_NEXT_DONE"}
                finish = "stop"
            elif latest_user.startswith("NO_SNAPSHOT_"):
                delta = {"role": "assistant", "content": "NO_SNAPSHOT_DONE"}
                finish = "stop"
            elif continuation:
                delta = {"role": "assistant", "content": "RESTORE_DONE"}
                finish = "stop"
            else:
                delta = {
                    "role": "assistant",
                    "tool_calls": [{
                        "index": 0,
                        "id": CALL_ID,
                        "type": "function",
                        "function": {"name": "write", "arguments": json.dumps({"path": "tracked.txt", "content": "two\n"})},
                    }],
                }
                finish = "tool_calls"
            response = {"choices": [{"index": 0, "finish_reason": finish, "delta": delta}]}
            stream = b"data: " + json.dumps(response).encode() + b"\n\n" + b"data: [DONE]\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(stream)))
            self.end_headers()
            self.wfile.write(stream)
            self.wfile.flush()
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1


class NativeRevertFilesTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_SNAPSHOT_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_SNAPSHOT_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_SNAPSHOT_RUST_BIN"]
        self.bun = os.environ["ROOT_SNAPSHOT_BUN"]
        self.host = os.environ["ROOT_SNAPSHOT_HOST"]
        self.database = self.artifacts / "native-revert-files.db"
        self.evidence_path = self.artifacts / "revert-files-evidence.json"
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.observed = {"fixture": {}, "operations": [], "captures": [], "cleanup": []}
        self.addCleanup(self._save)
        self._save()
        self.provider = _Provider()
        self.provider_state = {"started": False}
        self.addCleanup(self._close_provider_socket)
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.addCleanup(self._join_provider_thread)
        self.addCleanup(self._shutdown_provider)
        self.provider_thread.start()
        self.provider_state["started"] = True

    def _save(self):
        temporary = self.evidence_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.observed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.evidence_path)

    def _git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout.removesuffix("\n")

    def _fixture_state(self):
        tracked = self.root / "tracked.txt"
        untouched = self.root / "untouched.txt"
        index = (self.root / ".git" / "index").read_bytes()
        return {
            "head": self._git("rev-parse", "HEAD"),
            "indexSha256": hashlib.sha256(index).hexdigest(),
            "trackedBytesHex": tracked.read_bytes().hex(),
            "trackedMode": oct(tracked.stat().st_mode & 0o777),
            "untouchedBytesHex": untouched.read_bytes().hex(),
            "untouchedMode": oct(untouched.stat().st_mode & 0o777),
        }

    def _argv(self, database=None, snapshots=True):
        argv = [
            self.binary, "agent", "--db", str(database or self.database), "--directory", str(self.root),
            "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1",
            "--model", "local-revert-files", "--bun", self.bun, "--host", self.host,
            "--step-accounting", "logical", "--restart-recovery", "managed",
            "--tool-policy", "write", "--max-steps", "4", "--timeout-ms", "5000",
        ]
        if snapshots is not None:
            argv.extend(["--snapshots", "true" if snapshots else "false"])
        return argv

    def _register_agent(self, agent, label):
        state = {"receipt": None}
        self.addCleanup(self._cleanup_agent, agent, label, state)
        return state

    def _cleanup_agent(self, agent, label, state):
        if state["receipt"] is not None:
            return
        failures = []
        try:
            raw_outcome = agent.close()
        except BaseException as error:
            raw_outcome = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__} for {label}")
        outcome = raw_outcome if isinstance(raw_outcome, dict) else {"closeError": "invalid-close-receipt"}
        reply = outcome.get("reply")
        reply = reply if isinstance(reply, dict) else {}
        state["receipt"] = outcome
        self.observed["cleanup"].append({"agent": label, "outcome": outcome})
        if not reply.get("ok"):
            failures.append(f"public close failed for {label}")
        if outcome.get("exit") != 0:
            failures.append(f"Agent did not exit naturally for {label}")
        if outcome.get("fallback") is not None or outcome.get("errors"):
            failures.append(f"Agent cleanup reported fallback/errors for {label}")
        for field in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed"):
            if not outcome.get(field):
                failures.append(f"Agent cleanup did not confirm {field} for {label}")
        try:
            self._save()
        except BaseException as error:
            failures.append(f"cleanup evidence save failed for {label}: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _close_agent(self, agent, label, state):
        self._cleanup_agent(agent, label, state)

    def _cleanup_server_part(self, label, action):
        result = {"kind": label, "ok": True}
        try:
            action()
        except BaseException as error:
            result.update({"ok": False, "error": type(error).__name__})
        self.observed["cleanup"].append(result)
        failure = None if result["ok"] else f"{label} failed: {result['error']}"
        try:
            self._save()
        except BaseException as error:
            failure = "; ".join(filter(None, [failure, f"cleanup evidence save failed: {type(error).__name__}"]))
        if failure:
            self.fail(failure)

    def _shutdown_provider(self):
        if self.provider_state["started"]:
            self._cleanup_server_part("provider.shutdown", self.provider.shutdown)

    def _join_provider_thread(self):
        def join():
            if self.provider_thread.ident is not None:
                self.provider_thread.join(timeout=10)
            if self.provider_thread.is_alive():
                raise RuntimeError("provider thread remains alive")
            with self.provider.lock:
                if self.provider.active_handlers:
                    raise RuntimeError("provider handler remains active")
        self._cleanup_server_part("provider.join", join)

    def _close_provider_socket(self):
        self._cleanup_server_part("provider.socket-close", self.provider.server_close)

    def _send(self, agent, operation, fields=None, timeout=15):
        fields = fields or {}
        request = {"op": operation, "fields": fields}
        try:
            reply = agent.send(operation, timeout=timeout, **fields)
        except BaseException as error:
            request["reply"] = {"transportError": type(error).__name__}
            self.observed["operations"].append(request)
            try:
                self._save()
            except BaseException:
                pass
            raise
        request["reply"] = reply
        self.observed["operations"].append(request)
        self._save()
        return reply

    def _history(self, agent, session):
        reply = self._send(agent, "session.history", {"sessionID": session})
        return reply.get("result", {}).get("messages", []) if reply.get("ok") else []

    def _wait_history(self, agent, session, text):
        deadline = time.monotonic() + 20
        reply = None
        messages = []
        while time.monotonic() < deadline:
            reply = self._send(agent, "session.history", {"sessionID": session})
            messages = reply.get("result", {}).get("messages", []) if reply.get("ok") else []
            if any(message.get("role") == "assistant" and message.get("content") == text for message in messages):
                return reply, messages
            time.sleep(0.05)
        return reply, messages

    def _launch(self, Agent, label, database=None, snapshots=True):
        agent = Agent(self._argv(database, snapshots), self.artifacts, label)
        state = self._register_agent(agent, label)
        agent.start()
        return agent, state

    def _snapshot_rows(self, messages):
        return [message.get("snapshot") for message in messages if message.get("role") == "assistant" and isinstance(message.get("snapshot"), dict)]

    def test_stage_clear_commit_restores_files_and_history_boundary(self):
        Agent = _load_agent()
        session = "revert-files-session"
        original_item = "revert-files-input"
        next_item = "revert-files-next"
        before = self._fixture_state()
        self.observed["fixture"]["before"] = before
        self._save()
        first, first_state = self._launch(Agent, "revert-first")
        created = self._send(first, "session.create", {"sessionID": session})
        prompted = self._send(first, "session.prompt", {"sessionID": session, "itemID": original_item, "text": "RESTORE_FILES", "resume": True})
        history_reply, original_history = self._wait_history(first, session, "RESTORE_DONE")
        first_idle = self._send(first, "session.awaitIdle", {"sessionID": session, "_deadline": time.monotonic() + 25})
        with self.provider.lock:
            first_provider_requests = list(self.provider.requests)
        after_write = self._fixture_state()
        snapshots = self._snapshot_rows(original_history)
        original_user = next((message for message in original_history if message.get("role") == "user" and message.get("content") == "RESTORE_FILES"), None)
        self.observed["captures"].append({"phase": "after-write", "historyReply": history_reply, "history": original_history, "awaitIdle": first_idle, "snapshots": snapshots, "providerCount": len(first_provider_requests), "fixture": after_write})
        self._save()

        self.assertTrue(created.get("ok"))
        self.assertTrue(prompted.get("ok"))
        self.assertTrue(first_idle.get("ok"))
        self.assertIsNotNone(original_user)
        self.assertEqual(len(first_provider_requests), 2)
        self.assertEqual(after_write["trackedBytesHex"], WRITTEN_BYTES.hex())
        self.assertTrue(snapshots)
        self.assertTrue(all(isinstance(snapshot.get("start"), str) and snapshot["start"] for snapshot in snapshots))
        self.assertTrue(all(isinstance(snapshot.get("end"), str) and snapshot["end"] for snapshot in snapshots))
        self.assertTrue(any(snapshot["start"] != snapshot["end"] for snapshot in snapshots))
        self.assertEqual(before["head"], after_write["head"])
        self.assertEqual(before["indexSha256"], after_write["indexSha256"])
        self.assertEqual(before["trackedMode"], after_write["trackedMode"])

        unrelated = self.root / "untouched.txt"
        unrelated.write_bytes(UNRELATED_BYTES)
        after_unrelated_edit = self._fixture_state()
        self.observed["fixture"]["unrelatedEdited"] = after_unrelated_edit
        self._save()
        boundary_id = original_user["itemID"]
        staged = self._send(first, "session.revert.stage", {"sessionID": session, "messageID": boundary_id, "files": True})
        after_stage = self._fixture_state()
        staged_history = self._history(first, session)
        self.observed["captures"].append({"phase": "after-files-stage", "reply": staged, "history": staged_history, "fixture": after_stage})
        self._save()
        self.assertTrue(staged.get("ok"))
        self.assertEqual(staged.get("result"), {"messageID": boundary_id})
        self.assertEqual(after_stage["trackedBytesHex"], ORIGINAL_BYTES.hex())
        self.assertEqual(after_stage["trackedMode"], before["trackedMode"])
        self.assertEqual(after_stage["untouchedBytesHex"], UNRELATED_BYTES.hex())
        self.assertEqual(after_stage["untouchedMode"], before["untouchedMode"])
        self.assertEqual(after_stage["head"], before["head"])
        self.assertEqual(after_stage["indexSha256"], before["indexSha256"])
        self.assertEqual(staged_history, original_history)
        self._close_agent(first, "revert-first", first_state)

        reopened, reopened_state = self._launch(Agent, "revert-clear-reopen")
        reopened_history = self._history(reopened, session)
        clear = self._send(reopened, "session.revert.clear", {"sessionID": session})
        after_clear = self._fixture_state()
        cleared_history = self._history(reopened, session)
        self.observed["captures"].append({"phase": "after-clear", "historyBefore": reopened_history, "reply": clear, "historyAfter": cleared_history, "fixture": after_clear})
        self._save()
        self.assertEqual(reopened_history, original_history)
        self.assertTrue(clear.get("ok"))
        self.assertIsNone(clear.get("result"))
        self.assertEqual(after_clear["trackedBytesHex"], WRITTEN_BYTES.hex())
        self.assertEqual(after_clear["trackedMode"], before["trackedMode"])
        self.assertEqual(after_clear["untouchedBytesHex"], UNRELATED_BYTES.hex())
        self.assertEqual(after_clear["untouchedMode"], before["untouchedMode"])
        self.assertEqual(after_clear["head"], before["head"])
        self.assertEqual(after_clear["indexSha256"], before["indexSha256"])
        self.assertEqual(cleared_history, original_history)

        staged_default = self._send(reopened, "session.revert.stage", {"sessionID": session, "messageID": boundary_id})
        after_default_stage = self._fixture_state()
        committed = self._send(reopened, "session.revert.commit", {"sessionID": session})
        after_commit = self._fixture_state()
        committed_history = self._history(reopened, session)
        self.observed["captures"].append({"phase": "after-default-stage-commit", "stage": staged_default, "commit": committed, "history": committed_history, "fixture": after_commit})
        self._save()
        self.assertTrue(staged_default.get("ok"))
        self.assertEqual(staged_default.get("result"), {"messageID": boundary_id})
        self.assertEqual(after_default_stage["trackedBytesHex"], ORIGINAL_BYTES.hex())
        self.assertEqual(after_default_stage["trackedMode"], before["trackedMode"])
        self.assertEqual(after_default_stage["untouchedBytesHex"], UNRELATED_BYTES.hex())
        self.assertTrue(committed.get("ok"))
        self.assertIsNone(committed.get("result"))
        self.assertEqual(after_commit["trackedBytesHex"], ORIGINAL_BYTES.hex())
        self.assertEqual(after_commit["trackedMode"], before["trackedMode"])
        self.assertEqual(after_commit["untouchedBytesHex"], UNRELATED_BYTES.hex())
        self.assertEqual(after_commit["untouchedMode"], before["untouchedMode"])
        self.assertEqual(after_commit["head"], before["head"])
        self.assertEqual(after_commit["indexSha256"], before["indexSha256"])
        self.assertEqual(committed_history, [])
        self._close_agent(reopened, "revert-clear-reopen", reopened_state)

        final, final_state = self._launch(Agent, "revert-commit-reopen")
        final_history = self._history(final, session)
        final_state_fixture = self._fixture_state()
        next_prompt = self._send(final, "session.prompt", {"sessionID": session, "itemID": next_item, "text": "RESTORE_NEXT", "resume": True})
        next_reply, next_history = self._wait_history(final, session, "RESTORE_NEXT_DONE")
        next_idle = self._send(final, "session.awaitIdle", {"sessionID": session, "_deadline": time.monotonic() + 25})
        with self.provider.lock:
            all_provider_requests = list(self.provider.requests)
        self.observed["captures"].append({"phase": "after-commit-reopen-next", "historyBefore": final_history, "fixtureBeforeNext": final_state_fixture, "prompt": next_prompt, "historyReply": next_reply, "history": next_history, "awaitIdle": next_idle, "providerCount": len(all_provider_requests), "fixture": self._fixture_state()})
        self._save()
        self.assertEqual(final_history, [])
        self.assertEqual(final_state_fixture["trackedBytesHex"], ORIGINAL_BYTES.hex())
        self.assertEqual(final_state_fixture["trackedMode"], before["trackedMode"])
        self.assertEqual(final_state_fixture["untouchedBytesHex"], UNRELATED_BYTES.hex())
        self.assertEqual(final_state_fixture["untouchedMode"], before["untouchedMode"])
        self.assertTrue(next_prompt.get("ok"))
        self.assertTrue(next_idle.get("ok"))
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "RESTORE_NEXT_DONE" for message in next_history))
        self.assertEqual(len(all_provider_requests), 3)
        self.assertEqual(all_provider_requests[-1]["latestUser"], "RESTORE_NEXT")
        self.assertEqual(final_state_fixture["head"], before["head"])
        self.assertEqual(final_state_fixture["indexSha256"], before["indexSha256"])
        self.assertEqual(self._fixture_state()["trackedBytesHex"], ORIGINAL_BYTES.hex())
        self.assertEqual(self._fixture_state()["untouchedBytesHex"], UNRELATED_BYTES.hex())
        self._close_agent(final, "revert-commit-reopen", final_state)

        for label, snapshots in (("disabled-true", False), ("disabled-default", None)):
            database = self.artifacts / f"native-revert-files-{label}.db"
            disabled, disabled_state = self._launch(Agent, label, database, snapshots)
            disabled_session = f"revert-{label}"
            disabled_item = f"{disabled_session}-input"
            self._send(disabled, "session.create", {"sessionID": disabled_session})
            self._send(disabled, "session.prompt", {"sessionID": disabled_session, "itemID": disabled_item, "text": f"NO_SNAPSHOT_{label}", "resume": True})
            disabled_reply, disabled_history = self._wait_history(disabled, disabled_session, "NO_SNAPSHOT_DONE")
            disabled_idle = self._send(disabled, "session.awaitIdle", {"sessionID": disabled_session, "_deadline": time.monotonic() + 25})
            user = next((message for message in disabled_history if message.get("role") == "user" and message.get("itemID") == disabled_item), None)
            with self.provider.lock:
                provider_count_before_stage = len(self.provider.requests)
            with_files = self._send(disabled, "session.revert.stage", {"sessionID": disabled_session, "messageID": disabled_item, "files": True})
            omitted_files = self._send(disabled, "session.revert.stage", {"sessionID": disabled_session, "messageID": disabled_item})
            with self.provider.lock:
                provider_count_after_stage = len(self.provider.requests)
            self.observed["captures"].append({"phase": label, "historyReply": disabled_reply, "history": disabled_history, "awaitIdle": disabled_idle, "stageWithFiles": with_files, "stageOmittedFiles": omitted_files})
            self._save()
            self.assertIsNotNone(user)
            self.assertTrue(disabled_idle.get("ok"))
            self.assertFalse(self._snapshot_rows(disabled_history))
            self.assertFalse(with_files.get("ok"))
            self.assertEqual(with_files.get("error", {}).get("code"), "UNSUPPORTED_FILES")
            self.assertFalse(omitted_files.get("ok"))
            self.assertEqual(omitted_files.get("error", {}).get("code"), "UNSUPPORTED_FILES")
            self.assertEqual(provider_count_after_stage, provider_count_before_stage)
            self._close_agent(disabled, label, disabled_state)


if __name__ == "__main__":
    unittest.main()
