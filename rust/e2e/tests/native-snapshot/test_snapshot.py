"""Public JSONL coverage for logical-session Git snapshots."""

from __future__ import annotations

import http.server
import hashlib
import importlib.util
import json
import os
import subprocess
import threading
import time
import unittest
from pathlib import Path


CALL_ID = "call-snapshot-write"
OLD_BYTES = b"one\n"
NEW_BYTES = b"two\n"


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_snapshot_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


class _Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.requests = []
        self.lock = threading.Lock()
        super().__init__(("127.0.0.1", 0), _Handler)


class _Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        return

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with self.server.lock:
            self.server.requests.append({"path": self.path, "body": body})
            request_number = len(self.server.requests)
        if request_number == 1:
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
        else:
            delta = {"role": "assistant", "content": "SNAP_DONE"}
            finish = "stop"
        response = {"choices": [{"index": 0, "finish_reason": finish, "delta": delta}]}
        stream = b"data: " + json.dumps(response).encode() + b"\n\n" + b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(stream)))
        self.end_headers()
        self.wfile.write(stream)


class NativeSnapshotPublicTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_SNAPSHOT_PROJECT_DIR"])
        self.artifacts = Path(os.environ["ROOT_SNAPSHOT_ARTIFACT_DIR"])
        self.binary = os.environ["ROOT_SNAPSHOT_RUST_BIN"]
        self.bun = os.environ["ROOT_SNAPSHOT_BUN"]
        self.host = os.environ["ROOT_SNAPSHOT_HOST"]
        self.expected = json.loads(Path(os.environ["ROOT_SNAPSHOT_EXPECTED"]).read_text(encoding="utf-8"))
        self.excluded_sha256 = os.environ.get("ROOT_SNAPSHOT_EXCLUDED_SHA256")
        diff_manifest = os.environ.get("ROOT_SNAPSHOT_DIFF_EXPECTED")
        self.diff_expected = json.loads(Path(diff_manifest).read_text(encoding="utf-8")) if diff_manifest is not None else None
        self.database = self.artifacts / "native-snapshot.db"
        self.evidence_path = self.artifacts / "native-snapshot-evidence.json"
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.observed = {"expected": self.expected, "operations": [], "captures": [], "git": {}, "cleanup": []}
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

    def _state(self):
        return {
            "head": self._git("rev-parse", "HEAD"),
            "indexTree": self._git("write-tree"),
            "fileBytesHex": (self.root / "tracked.txt").read_bytes().hex(),
            "fileMode": oct((self.root / "tracked.txt").stat().st_mode & 0o777),
            "status": self._git("status", "--porcelain"),
        }

    def _excluded_state(self):
        path = self.root / "excluded.key"
        content = path.read_bytes()
        exclude_file = self.root / ".git" / "info" / "exclude"
        check_ignore = subprocess.run(["git", "check-ignore", "excluded.key"], cwd=self.root, capture_output=True, text=True, check=False)
        index = (self.root / ".git" / "index").read_bytes()
        return {
            "path": "excluded.key",
            "bytesLength": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "mode": oct(path.stat().st_mode & 0o777),
            "excludeFileSha256": hashlib.sha256(exclude_file.read_bytes()).hexdigest(),
            "checkIgnore": {"returnCode": check_ignore.returncode, "stdout": check_ignore.stdout, "stderr": check_ignore.stderr},
            "indexSha256": hashlib.sha256(index).hexdigest(),
        }

    def _diff_fixture_state(self):
        index = (self.root / ".git" / "index").read_bytes()
        path = self.root / "tracked.txt"
        return {
            "head": self._git("rev-parse", "HEAD"),
            "indexSha256": hashlib.sha256(index).hexdigest(),
            "mode": oct(path.stat().st_mode & 0o777),
            "bytesHex": path.read_bytes().hex(),
        }

    def _diff(self, agent, session, fields=None):
        request_fields = {"sessionID": session}
        request_fields.update(fields or {})
        try:
            reply = agent.send("session.diff", **request_fields)
        except BaseException as error:
            reply = {"transportError": type(error).__name__}
            self.observed.setdefault("operations", []).append({"op": "session.diff", "fields": request_fields, "reply": reply})
            self._save()
            raise
        self.observed.setdefault("operations", []).append({"op": "session.diff", "fields": request_fields, "reply": reply})
        self._save()
        return reply

    def _argv(self):
        return [
            self.binary, "agent", "--db", str(self.database), "--directory", str(self.root),
            "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1",
            "--model", "local-snapshot", "--bun", self.bun, "--host", self.host,
            "--step-accounting", "logical", "--restart-recovery", "managed",
            "--tool-policy", "write", "--snapshots", "true", "--max-steps", "4", "--timeout-ms", "5000",
        ]

    def _register_agent(self, agent, label):
        state = {"receipt": None}
        self.addCleanup(self._cleanup_agent, agent, label, state)
        return state

    def _cleanup_agent(self, agent, label, state):
        if state["receipt"] is not None:
            return
        failures = []
        try:
            outcome = agent.close()
        except BaseException as error:
            outcome = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__} for {label}")
        state["receipt"] = outcome
        self.observed["cleanup"].append({"agent": label, "outcome": outcome})
        if not outcome.get("reply", {}).get("ok"):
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
        outcome = {"kind": label, "ok": True}
        try:
            action()
        except BaseException as error:
            outcome.update({"ok": False, "error": type(error).__name__})
        self.observed["cleanup"].append(outcome)
        failure = None if outcome["ok"] else f"{label} failed: {outcome['error']}"
        try:
            self._save()
        except BaseException as error:
            failure = "; ".join(filter(None, [failure, f"cleanup evidence save failed: {type(error).__name__}"]))
        if failure:
            self.fail(failure)

    def _shutdown_provider(self):
        if not self.provider_state["started"]:
            return
        self._cleanup_server_part("provider.shutdown", self.provider.shutdown)

    def _join_provider_thread(self):
        def join():
            self.provider_thread.join(timeout=10)
            if self.provider_thread.is_alive():
                raise RuntimeError("provider thread remains alive")
        self._cleanup_server_part("provider.join", join)

    def _close_provider_socket(self):
        self._cleanup_server_part("provider.socket-close", self.provider.server_close)

    def _history(self, agent, session):
        reply = agent.send("session.history", sessionID=session)
        self.observed["operations"].append({"op": "session.history", "reply": reply})
        return reply

    def test_write_and_next_step_snapshots_survive_session_reopen(self):
        session = "snapshot-session"
        before = self._state()
        self.observed["git"]["before"] = before
        if self.diff_expected is not None:
            self.observed["diff"] = {"expected": self.diff_expected}
        excluded_before = self._excluded_state() if self.excluded_sha256 is not None else None
        if excluded_before is not None:
            self.observed["excluded"] = {"before": excluded_before}
        self._save()
        Agent = _load_agent()
        provider_start = len(self.provider.requests)
        first = Agent(self._argv(), self.artifacts, "snapshot-first")
        first_state = self._register_agent(first, "first")
        first.start()
        created = first.send("session.create", sessionID=session)
        self.observed["operations"].append({"op": "session.create", "reply": created})
        prompted = first.send("session.prompt", sessionID=session, itemID="snapshot-item", text="SNAP_WRITE", resume=True)
        self.observed["operations"].append({"op": "session.prompt", "reply": prompted})
        deadline = time.monotonic() + 20
        history_reply = None
        history = None
        while time.monotonic() < deadline:
            history_reply = self._history(first, session)
            if history_reply.get("ok"):
                history = history_reply["result"]
                messages = history.get("messages", [])
                if any(message.get("role") == "assistant" and message.get("content") == "SNAP_DONE" for message in messages):
                    break
            time.sleep(0.05)
        with self.provider.lock:
            requests = list(self.provider.requests[provider_start:])
        after = self._state()
        excluded_after = self._excluded_state() if excluded_before is not None else None
        if excluded_after is not None:
            self.observed["excluded"]["afterWrite"] = excluded_after
        self.observed["captures"].append({"history": history, "historyReply": history_reply, "providerRequests": requests, "agentFrames": [entry["frame"] for entry in first.frames], "agentRequests": [entry["request"] for entry in first.requests]})
        self.observed["git"]["afterWrite"] = after
        self._save()

        self.assertTrue(created.get("ok"))
        self.assertTrue(prompted.get("ok"))
        self.assertIsNotNone(history)
        self.assertEqual(len(requests), 2)
        provider_messages = requests[1]["body"]["messages"]
        first_call = next(call for message in provider_messages for call in message.get("tool_calls", []) if call.get("id") == CALL_ID)
        self.assertEqual(first_call["function"]["name"], "write")
        self.assertEqual(json.loads(first_call["function"]["arguments"]), {"path": "tracked.txt", "content": "two\n"})
        self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == CALL_ID for message in provider_messages))
        history_messages = history["messages"]
        snapshot_messages = [message for message in history_messages if message.get("snapshot") is not None]
        self.assertGreaterEqual(len(snapshot_messages), 2)
        first_snapshot = snapshot_messages[0]["snapshot"]
        second_snapshot = snapshot_messages[1]["snapshot"]
        self.assertEqual(first_snapshot, {"start": self.expected["start"], "end": self.expected["end"]})
        self.assertNotEqual(first_snapshot["start"], first_snapshot["end"])
        self.assertEqual(second_snapshot, {"start": first_snapshot["end"], "end": first_snapshot["end"]})
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "SNAP_DONE" for message in history_messages))
        self.assertEqual(before["head"], after["head"])
        self.assertEqual(before["indexTree"], after["indexTree"])
        self.assertEqual(before["fileMode"], after["fileMode"])
        self.assertEqual(after["fileBytesHex"], NEW_BYTES.hex())
        self.assertEqual(after["indexTree"], self.expected["start"])
        self.assertEqual(after["status"], " M tracked.txt")
        self.assertFalse(any("snapshot" in message for request in requests for message in request["body"].get("messages", [])))
        if excluded_before is not None:
            self.assertEqual(excluded_before["sha256"], self.excluded_sha256)
            self.assertEqual(excluded_after, excluded_before)
            self.assertEqual(excluded_before["checkIgnore"]["returnCode"], 0)
            self.assertEqual(excluded_before["checkIgnore"]["stdout"].strip(), "excluded.key")
        diff_before_state = None
        if self.diff_expected is not None:
            await_idle = first.send("session.awaitIdle", sessionID=session, _deadline=time.monotonic() + 25)
            self.observed["operations"].append({"op": "session.awaitIdle", "reply": await_idle})
            diff_before_state = self._diff_fixture_state()
            diff_history_before_reply = self._history(first, session)
            diff_history_before = diff_history_before_reply.get("result") if diff_history_before_reply.get("ok") else None
            explicit = self._diff(first, session, {"from": "snapshot-item"})
            omitted = self._diff(first, session)
            empty_session = "snapshot-empty-session"
            empty_create = first.send("session.create", sessionID=empty_session)
            self.observed["operations"].append({"op": "session.create", "reply": empty_create})
            empty_diff = self._diff(first, empty_session)
            foreign_session = "snapshot-foreign-session"
            foreign_item = "snapshot-foreign-item"
            foreign_create = first.send("session.create", sessionID=foreign_session)
            self.observed["operations"].append({"op": "session.create", "reply": foreign_create})
            foreign_prompt = first.send("session.prompt", sessionID=foreign_session, itemID=foreign_item, text="FOREIGN", resume=True)
            self.observed["operations"].append({"op": "session.prompt", "reply": foreign_prompt})
            foreign_idle = first.send("session.awaitIdle", sessionID=foreign_session, _deadline=time.monotonic() + 25)
            self.observed["operations"].append({"op": "session.awaitIdle", "reply": foreign_idle})
            unknown_session = self._diff(first, "snapshot-unknown-session")
            unknown_item = self._diff(first, session, {"from": "snapshot-unknown-item"})
            foreign_from = self._diff(first, session, {"from": foreign_item})
            invalid_from = self._diff(first, session, {"from": []})
            unsupported_to = self._diff(first, session, {"to": "snapshot-item"})
            unsupported_context = self._diff(first, session, {"context": 3})
            diff_history_after_reply = self._history(first, session)
            diff_history_after = diff_history_after_reply.get("result") if diff_history_after_reply.get("ok") else None
            diff_after_state = self._diff_fixture_state()
            self.observed["diff"].update({
                "before": {"fixture": diff_before_state, "historyReply": diff_history_before_reply, "history": diff_history_before},
                "observed": {
                    "explicitFrom": explicit, "omittedFrom": omitted, "emptySession": empty_diff,
                    "unknownSession": unknown_session, "unknownItem": unknown_item, "foreignFrom": foreign_from,
                    "invalidFrom": invalid_from, "unsupportedTo": unsupported_to, "unsupportedContext": unsupported_context,
                },
                "after": {"fixture": diff_after_state, "historyReply": diff_history_after_reply, "history": diff_history_after},
            })
            self._save()
            self.assertTrue(await_idle.get("ok"))
            self.assertTrue(empty_create.get("ok"))
            self.assertTrue(foreign_create.get("ok"))
            self.assertTrue(foreign_prompt.get("ok"))
            self.assertTrue(foreign_idle.get("ok"))
            expected_data = self.diff_expected["data"]
            self.assertEqual(explicit.get("result"), {"data": expected_data})
            self.assertEqual(omitted.get("result"), {"data": expected_data})
            self.assertEqual(explicit.get("result"), omitted.get("result"))
            self.assertTrue(expected_data)
            self.assertTrue(expected_data[0]["patch"].endswith("\n"))
            self.assertEqual(expected_data[0]["file"], "tracked.txt")
            self.assertEqual(empty_diff.get("result"), {"data": []})
            self.assertEqual(unknown_session.get("error", {}).get("code"), "NOT_FOUND")
            self.assertEqual(unknown_item.get("error", {}).get("code"), "NOT_FOUND")
            self.assertEqual(foreign_from.get("error", {}).get("code"), "NOT_FOUND")
            self.assertEqual(invalid_from.get("error", {}).get("code"), "INVALID_REQUEST")
            self.assertEqual(unsupported_to.get("error", {}).get("code"), "INVALID_REQUEST")
            self.assertEqual(unsupported_context.get("error", {}).get("code"), "INVALID_REQUEST")
            self.assertTrue(diff_history_before_reply.get("ok"))
            self.assertTrue(diff_history_after_reply.get("ok"))
            self.assertEqual(diff_history_after, diff_history_before)
            self.assertEqual(diff_after_state, diff_before_state)
        self._close_agent(first, "first", first_state)

        reopened = Agent(self._argv(), self.artifacts, "snapshot-reopened")
        reopened_state = self._register_agent(reopened, "reopened")
        reopened.start()
        reopened_reply = self._history(reopened, session)
        reopened_history = reopened_reply.get("result") if reopened_reply.get("ok") else None
        excluded_reopened = self._excluded_state() if excluded_before is not None else None
        if excluded_reopened is not None:
            self.observed["excluded"]["afterReopen"] = excluded_reopened
        self.observed["captures"].append({"reopenedHistoryReply": reopened_reply, "reopenedHistory": reopened_history})
        self._save()
        self.assertTrue(reopened_reply.get("ok"))
        reopened_snapshots = [message.get("snapshot") for message in reopened_history["messages"] if message.get("snapshot") is not None]
        self.assertEqual(reopened_snapshots[:2], [first_snapshot, second_snapshot])
        if excluded_before is not None:
            self.assertEqual(excluded_reopened, excluded_before)
        if self.diff_expected is not None:
            reopened_idle = reopened.send("session.awaitIdle", sessionID=session, _deadline=time.monotonic() + 25)
            reopened_diff = self._diff(reopened, session, {"from": "snapshot-item"})
            reopened_default_diff = self._diff(reopened, session)
            reopened_history_reply = self._history(reopened, session)
            reopened_diff_history = reopened_history_reply.get("result") if reopened_history_reply.get("ok") else None
            reopened_diff_state = self._diff_fixture_state()
            self.observed["diff"]["reopened"] = {
                "awaitIdle": reopened_idle, "explicitFrom": reopened_diff,
                "omittedFrom": reopened_default_diff, "historyReply": reopened_history_reply,
                "history": reopened_diff_history, "fixture": reopened_diff_state,
            }
            self._save()
            self.assertTrue(reopened_idle.get("ok"))
            self.assertEqual(reopened_diff.get("result"), {"data": self.diff_expected["data"]})
            self.assertEqual(reopened_default_diff.get("result"), {"data": self.diff_expected["data"]})
            self.assertTrue(reopened_history_reply.get("ok"))
            self.assertEqual(reopened_diff_history, reopened_history)
            self.assertEqual(reopened_diff_state, diff_before_state)
        self._close_agent(reopened, "reopened", reopened_state)


if __name__ == "__main__":
    unittest.main()
