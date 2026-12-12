"""Public JSONL coverage for instruction-file snapshot epochs."""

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


CALL_ID = "call-instruction-epoch-write"
BASE_INSTRUCTIONS = "EPOCH_FILE_BASE_A"
CHANGED_INSTRUCTIONS = "EPOCH_FILE_CHANGE_B"
MUTATION_COMMAND = "printf 'EPOCH_FILE_CHANGE_B\\n' > AGENTS.md"
INSTRUCTION_UPDATE = "The instructions changed:\nInstructions from: {path}\nEPOCH_FILE_CHANGE_B\n"


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_instruction_epoch_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


def _digest(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _content_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(block.get("text", "") for block in content if isinstance(block, dict))
    return ""


def _escape_instruction_text(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _instruction_wrapper(text):
    return f"<system-update>\n{_escape_instruction_text(text)}\n</system-update>"


class _Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        self.active_handlers = 0
        self.command = MUTATION_COMMAND
        self.workdir = None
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
            user_texts = [_content_text(message.get("content")) for message in messages if message.get("role") == "user"]
            all_user_text = "\n".join(user_texts)
            continuation = any(message.get("role") == "tool" and message.get("tool_call_id") == CALL_ID for message in messages)
            with self.server.lock:
                self.server.requests.append({"path": self.path, "model": body.get("model"), "messages": messages})
            if "AFTER_FILE_REVERT" in all_user_text:
                delta = {"role": "assistant", "content": "EPOCH_FILE_DONE"}
                finish = "stop"
            elif "OBSERVE_CHANGED" in all_user_text:
                delta = {"role": "assistant", "content": "OBSERVE_DONE"}
                finish = "stop"
            elif "MUTATE_AGENTS" in all_user_text and continuation:
                delta = {"role": "assistant", "content": "MUTATE_DONE"}
                finish = "stop"
            elif "MUTATE_AGENTS" in all_user_text:
                delta = {
                    "role": "assistant",
                    "tool_calls": [{
                        "index": 0,
                        "id": CALL_ID,
                        "type": "function",
                        "function": {"name": "shell", "arguments": json.dumps({"command": self.server.command, "workdir": self.server.workdir, "timeout": 5000})},
                    }],
                }
                finish = "tool_calls"
            elif "KEEP_BEFORE_MUTATION" in all_user_text:
                delta = {"role": "assistant", "content": "KEEP_DONE"}
                finish = "stop"
            else:
                delta = {"role": "assistant", "content": "EPOCH_FILE_DONE"}
                finish = "stop"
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


class NativeInstructionEpochTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_SNAPSHOT_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_SNAPSHOT_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_SNAPSHOT_RUST_BIN"]
        self.bun = os.environ["ROOT_SNAPSHOT_BUN"]
        self.host = os.environ["ROOT_SNAPSHOT_HOST"]
        self.agents_file = self.root / "AGENTS.md"
        self.database = self.artifacts / "instruction-epoch.db"
        self.evidence_dir = self.artifacts / "instruction-epoch"
        self.transport_dir = self.evidence_dir / "transport"
        self.evidence_path = self.evidence_dir / "instruction-epoch-evidence.json"
        self.evidence_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.transport_dir.mkdir(mode=0o700, exist_ok=True)
        self.tmpdir = self.evidence_dir / "tmp"
        self.tmpdir.mkdir(mode=0o700, exist_ok=True)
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
        self.provider.workdir = str(self.root)

    def _save(self):
        temporary = self.evidence_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.observed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.evidence_path)

    def _git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout.removesuffix("\n")

    def _project_state(self):
        files = {}
        for path in sorted(item for item in self.root.rglob("*") if ".git" not in item.relative_to(self.root).parts):
            relative = path.relative_to(self.root).as_posix()
            if path.is_symlink():
                files[relative] = {"type": "symlink", "target": os.readlink(path)}
            elif path.is_file():
                data = path.read_bytes()
                files[relative] = {"type": "file", **_digest(data), "mode": oct(path.stat().st_mode & 0o777)}
            elif path.is_dir():
                files[relative] = {"type": "directory"}
        return files

    def _git_state(self):
        return {
            "head": self._git("rev-parse", "HEAD"),
            "indexSha256": hashlib.sha256((self.root / ".git" / "index").read_bytes()).hexdigest(),
        }

    def _argv(self):
        return [
            self.binary, "agent", "--db", str(self.database), "--directory", str(self.root),
            "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1",
            "--model", "local-instruction-epoch", "--bun", self.bun, "--host", self.host,
            "--step-accounting", "logical", "--restart-recovery", "managed",
            "--tool-policy", "shell", "--instructions", "v2", "--snapshots", "true",
            "--max-steps", "4", "--timeout-ms", "5000",
        ]

    def _register_agent(self, agent, label):
        state = {"receipt": None}
        self.addCleanup(self._cleanup_agent, agent, label, state)
        return state

    def _cleanup_agent(self, agent, label, state):
        if state["receipt"] is not None:
            return
        failures = []
        old_tmpdir = os.environ.get("TMPDIR")
        os.environ["TMPDIR"] = str(self.tmpdir)
        try:
            raw_outcome = agent.close()
        except BaseException as error:
            raw_outcome = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__} for {label}")
        finally:
            if old_tmpdir is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = old_tmpdir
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

    def _reply_summary(self, operation, reply):
        result = {"ok": reply.get("ok"), "error": reply.get("error")}
        if operation == "session.history" and reply.get("ok"):
            result["messages"] = self._message_summaries(reply.get("result", {}).get("messages", []))
        elif "result" in reply:
            result["result"] = reply.get("result")
        return result

    def _message_summaries(self, messages):
        rows = []
        for message in messages:
            row = {key: message[key] for key in ("id", "type", "role", "itemID", "seq", "tool_call_id", "name") if key in message}
            content = message.get("content")
            if isinstance(content, str):
                row["content"] = content if len(content) < 1024 else {"sha256": _digest(content)["sha256"], "bytes": len(content.encode())}
            if isinstance(message.get("snapshot"), dict):
                row["snapshot"] = message["snapshot"]
            if message.get("tool_calls"):
                row["tool_calls"] = message["tool_calls"]
            rows.append(row)
        return rows

    def _send(self, agent, operation, fields=None, deadline=None):
        fields = fields or {}
        request = {"op": operation, "fields": fields}
        try:
            reply = agent.send(operation, _deadline=deadline, **fields)
        except BaseException as error:
            request["reply"] = {"transportError": type(error).__name__}
            self.observed["operations"].append(request)
            try:
                self._save()
            except BaseException:
                pass
            raise
        request["reply"] = self._reply_summary(operation, reply)
        self.observed["operations"].append(request)
        self._save()
        return reply

    def _history(self, agent, session):
        reply = self._send(agent, "session.history", {"sessionID": session})
        return reply, reply.get("result", {}).get("messages", []) if reply.get("ok") else []

    def _wait_history(self, agent, session, response_text):
        deadline = time.monotonic() + 25
        reply = None
        messages = []
        while time.monotonic() < deadline:
            reply, messages = self._history(agent, session)
            if any(message.get("role") == "assistant" and message.get("content") == response_text for message in messages):
                return reply, messages
            time.sleep(0.05)
        return reply, messages

    def _launch(self, Agent, label):
        agent = Agent(self._argv(), self.transport_dir, label)
        state = self._register_agent(agent, label)
        old_tmpdir = os.environ.get("TMPDIR")
        os.environ["TMPDIR"] = str(self.tmpdir)
        try:
            agent.start()
        finally:
            if old_tmpdir is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = old_tmpdir
        return agent, state

    def _provider_capture(self, request):
        messages = request.get("messages", [])
        rows = []
        for message in messages:
            content = _content_text(message.get("content"))
            rows.append({
                "role": message.get("role"),
                "content": content if len(content) < 1024 else {"sha256": _digest(content)["sha256"], "bytes": len(content.encode())},
                "toolCalls": [{"id": call.get("id"), "name": call.get("function", {}).get("name"), "arguments": call.get("function", {}).get("arguments")} for call in message.get("tool_calls", [])],
                "toolCallID": message.get("tool_call_id"),
            })
        return rows

    def _read_instructions(self, request, role_set):
        return "\n".join(_content_text(message.get("content")) for message in request.get("messages", []) if message.get("role") in role_set)

    def _wait_idle(self, agent, session):
        return self._send(agent, "session.awaitIdle", {"sessionID": session}, deadline=time.monotonic() + 25)

    def test_instruction_file_epoch_restores_and_truncates(self):
        Agent = _load_agent()
        session = "instruction-epoch-session"
        keep_item = "instruction-epoch-keep"
        mutate_item = "instruction-epoch-mutate"
        observe_item = "instruction-epoch-observe"
        next_item = "instruction-epoch-next"
        original_instruction_text = f"Instructions from: {self.agents_file}\n{BASE_INSTRUCTIONS}"
        changed_instruction_text = INSTRUCTION_UPDATE.format(path=self.agents_file)
        expected_update_wrapper = _instruction_wrapper(changed_instruction_text)
        before_project = self._project_state()
        before_git = self._git_state()
        self.observed["fixture"] = {"beforeProject": before_project, "beforeGit": before_git, "agentsPath": str(self.agents_file)}
        self._save()

        first, first_state = self._launch(Agent, "instruction-epoch-first")
        created = self._send(first, "session.create", {"sessionID": session})
        keep_prompt = self._send(first, "session.prompt", {"sessionID": session, "itemID": keep_item, "text": "KEEP_BEFORE_MUTATION", "resume": True})
        keep_reply, keep_history = self._wait_history(first, session, "KEEP_DONE")
        keep_idle = self._wait_idle(first, session)
        with self.provider.lock:
            after_keep_requests = list(self.provider.requests)
        self.observed["captures"].append({"phase": "keep", "reply": keep_reply, "history": self._message_summaries(keep_history), "provider": self._provider_capture(after_keep_requests[0]) if after_keep_requests else []})
        self._save()

        self.assertTrue(created.get("ok"))
        self.assertTrue(keep_prompt.get("ok"))
        self.assertTrue(keep_idle.get("ok"))
        self.assertEqual(self.agents_file.read_text(encoding="utf-8"), BASE_INSTRUCTIONS + "\n")
        self.assertIn(original_instruction_text, self._read_instructions(after_keep_requests[0], {"system", "developer"}))
        self.assertEqual(len(after_keep_requests), 1)

        mutate_prompt = self._send(first, "session.prompt", {"sessionID": session, "itemID": mutate_item, "text": "MUTATE_AGENTS", "resume": True})
        mutate_reply, mutate_history = self._wait_history(first, session, "MUTATE_DONE")
        mutate_idle = self._wait_idle(first, session)
        with self.provider.lock:
            after_mutate_requests = list(self.provider.requests)
        mutation_command = [
            call for request in after_mutate_requests for message in request.get("messages", [])
            for call in message.get("tool_calls", []) if call.get("id") == CALL_ID
        ]
        snapshots = [message.get("snapshot") for message in mutate_history if message.get("role") == "assistant" and isinstance(message.get("snapshot"), dict)]
        after_mutation_project = self._project_state()
        self.observed["captures"].append({"phase": "mutated", "reply": mutate_reply, "history": self._message_summaries(mutate_history), "provider": [self._provider_capture(request) for request in after_mutate_requests], "snapshots": snapshots, "project": after_mutation_project})
        self._save()
        self.assertTrue(mutate_prompt.get("ok"))
        self.assertTrue(mutate_idle.get("ok"))
        self.assertEqual(self.agents_file.read_text(encoding="utf-8"), CHANGED_INSTRUCTIONS + "\n")
        self.assertEqual(len(mutation_command), 1)
        self.assertEqual(mutation_command[0].get("function", {}).get("name"), "shell")
        self.assertEqual(json.loads(mutation_command[0]["function"]["arguments"]), {"command": MUTATION_COMMAND, "workdir": str(self.root), "timeout": 5000})
        self.assertEqual(len(after_mutate_requests), 3)
        self.assertTrue(any(snapshot.get("start") and snapshot.get("end") and snapshot["start"] != snapshot["end"] for snapshot in snapshots))

        (self.root / "untouched.txt").write_text("manual\n", encoding="utf-8")
        observe_prompt = self._send(first, "session.prompt", {"sessionID": session, "itemID": observe_item, "text": "OBSERVE_CHANGED", "resume": True})
        observe_reply, observe_history = self._wait_history(first, session, "OBSERVE_DONE")
        observe_idle = self._wait_idle(first, session)
        with self.provider.lock:
            all_before_commit_requests = list(self.provider.requests)
        observe_request = all_before_commit_requests[-1]
        user_messages = [_content_text(message.get("content")) for message in observe_request.get("messages", []) if message.get("role") == "user"]
        instruction_updates = [message for message in observe_history if message.get("type") == "instructions" and message.get("role") == "system"]
        observed_project = self._project_state()
        observed_git = self._git_state()
        self.observed["captures"].append({"phase": "observed-changed", "reply": observe_reply, "history": self._message_summaries(observe_history), "provider": self._provider_capture(observe_request), "project": observed_project, "git": observed_git})
        self._save()
        self.assertTrue(observe_prompt.get("ok"))
        self.assertTrue(observe_idle.get("ok"))
        self.assertTrue(any(expected_update_wrapper in content for content in user_messages))
        self.assertTrue(any(message.get("content") == changed_instruction_text for message in instruction_updates))
        self.assertEqual(observed_project["AGENTS.md"]["sha256"], _digest(CHANGED_INSTRUCTIONS + "\n")["sha256"])
        self.assertEqual(observed_project["untouched.txt"]["sha256"], _digest("manual\n")["sha256"])
        self.assertEqual(observed_git, before_git)

        mutation_user = next((message for message in observe_history if message.get("role") == "user" and message.get("itemID") == mutate_item), None)
        self.assertIsNotNone(mutation_user)
        stage = self._send(first, "session.revert.stage", {"sessionID": session, "messageID": mutate_item, "files": True})
        staged_project = self._project_state()
        stage_history_reply, stage_history = self._history(first, session)
        self.observed["captures"].append({"phase": "staged", "reply": stage, "historyReply": stage_history_reply, "history": self._message_summaries(stage_history), "project": staged_project})
        self._save()
        self.assertTrue(stage.get("ok"))
        self.assertEqual(stage.get("result"), {"messageID": mutate_item})
        self.assertEqual(self.agents_file.read_text(encoding="utf-8"), BASE_INSTRUCTIONS + "\n")
        self.assertEqual(staged_project["untouched.txt"]["sha256"], _digest("manual\n")["sha256"])
        self.assertEqual(self._git_state(), before_git)
        self.assertEqual(stage_history, observe_history)
        commit = self._send(first, "session.revert.commit", {"sessionID": session})
        committed_history_reply, committed_history = self._history(first, session)
        committed_project = self._project_state()
        self.observed["captures"].append({"phase": "committed", "reply": commit, "historyReply": committed_history_reply, "history": self._message_summaries(committed_history), "project": committed_project, "git": self._git_state()})
        self._save()
        self.assertTrue(commit.get("ok"))
        self.assertIsNone(commit.get("result"))
        self.assertEqual(committed_history, keep_history)
        self.assertFalse(any(message.get("itemID") in (mutate_item, observe_item) for message in committed_history))
        self.assertFalse(any(CHANGED_INSTRUCTIONS in _content_text(message.get("content")) for message in committed_history))
        self.assertEqual(committed_project["AGENTS.md"]["sha256"], _digest(BASE_INSTRUCTIONS + "\n")["sha256"])
        self.assertEqual(committed_project["untouched.txt"]["sha256"], _digest("manual\n")["sha256"])
        self.assertEqual(self._git_state(), before_git)
        self._close_agent(first, "instruction-epoch-first", first_state)

        reopened, reopened_state = self._launch(Agent, "instruction-epoch-reopen")
        reopened_history_reply, reopened_history = self._history(reopened, session)
        reopened_project = self._project_state()
        after_prompt = self._send(reopened, "session.prompt", {"sessionID": session, "itemID": next_item, "text": "AFTER_FILE_REVERT", "resume": True})
        after_reply, after_history = self._wait_history(reopened, session, "EPOCH_FILE_DONE")
        after_idle = self._wait_idle(reopened, session)
        with self.provider.lock:
            final_requests = list(self.provider.requests)
        after_request = final_requests[-1]
        after_system = self._read_instructions(after_request, {"system", "developer"})
        after_all_text = "\n".join(_content_text(message.get("content")) for message in after_request.get("messages", []))
        final_project = self._project_state()
        self.observed["captures"].append({"phase": "reopened-next", "historyReply": reopened_history_reply, "history": self._message_summaries(reopened_history), "prompt": after_prompt, "reply": after_reply, "historyAfter": self._message_summaries(after_history), "awaitIdle": after_idle, "provider": self._provider_capture(after_request), "projectBefore": reopened_project, "projectAfter": final_project, "providerCount": len(final_requests)})
        self._save()
        self.assertEqual(reopened_history, keep_history)
        self.assertEqual(reopened_project["AGENTS.md"]["sha256"], _digest(BASE_INSTRUCTIONS + "\n")["sha256"])
        self.assertEqual(reopened_project["untouched.txt"]["sha256"], _digest("manual\n")["sha256"])
        self.assertTrue(after_prompt.get("ok"))
        self.assertTrue(after_idle.get("ok"))
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "EPOCH_FILE_DONE" for message in after_history))
        self.assertIn(original_instruction_text, after_system)
        self.assertIn("KEEP_BEFORE_MUTATION", after_all_text)
        self.assertIn("KEEP_DONE", after_all_text)
        self.assertNotIn(CHANGED_INSTRUCTIONS, after_all_text)
        self.assertNotIn("MUTATE_AGENTS", after_all_text)
        self.assertNotIn("OBSERVE_CHANGED", after_all_text)
        self.assertEqual(len(final_requests), 5)
        self.assertEqual(final_project["AGENTS.md"]["sha256"], _digest(BASE_INSTRUCTIONS + "\n")["sha256"])
        self.assertEqual(final_project["untouched.txt"]["sha256"], _digest("manual\n")["sha256"])
        self.assertEqual(self._git_state(), before_git)
        self._close_agent(reopened, "instruction-epoch-reopen", reopened_state)


if __name__ == "__main__":
    unittest.main()
