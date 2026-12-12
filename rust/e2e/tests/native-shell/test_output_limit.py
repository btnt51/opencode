"""Public JSONL coverage for the native shell output byte limit."""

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
import uuid
from pathlib import Path


OUTPUT_CAP = 262144
OUTPUT_COMMAND = "python3 -c 'import sys; sys.stdout.write(\"X\" * 262145 + \"\\n\")'"
CALL_ID = "shell-output-limit-call"


def _load_public_agent():
    path = Path(__file__).with_name("test_shell.py")
    spec = importlib.util.spec_from_file_location("approved_public_shell_transport", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public shell transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


def _digest(text):
    data = text.encode("utf-8") if isinstance(text, str) else text
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _message_summary(message):
    result = {"role": message.get("role")}
    for key in ("tool_call_id", "name", "itemID", "status"):
        if key in message:
            result[key] = message[key]
    content = message.get("content")
    if isinstance(content, str):
        result["content"] = _digest(content)
        if content in ("LIMIT_DONE", "NEXT_DONE", "LIMIT", "continue"):
            result["text"] = content
    elif content is not None:
        result["contentType"] = type(content).__name__
    return result


def _process_start_tick(pid):
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    remainder = stat[stat.rfind(")") + 2 :].split()
    return remainder[19] if len(remainder) > 19 else None


class _Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.lock = threading.Lock()
        self.accepts = 0
        self.requests = []
        self.active_handlers = 0
        self.command = OUTPUT_COMMAND
        self.workdir = None
        self.timeout = 5000
        super().__init__(("127.0.0.1", 0), _ProviderHandler)

    def get_request(self):
        connection, address = super().get_request()
        with self.lock:
            self.accepts += 1
        return connection, address


class _ProviderHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        with self.server.lock:
            self.server.active_handlers += 1
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            messages = body.get("messages", [])
            latest_user = next((message.get("content", "") for message in reversed(messages) if message.get("role") == "user"), "")
            continuation = any(message.get("role") == "tool" for message in messages)
            with self.server.lock:
                self.server.requests.append({"path": self.path, "model": body.get("model"), "messages": messages, "latestUser": latest_user, "toolNames": [tool.get("function", {}).get("name") for tool in body.get("tools", [])]})
                request_number = len(self.server.requests)
            if latest_user == "continue":
                delta = {"role": "assistant", "content": "NEXT_DONE"}
                finish = "stop"
            elif continuation:
                delta = {"role": "assistant", "content": "LIMIT_DONE"}
                finish = "stop"
            else:
                delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": CALL_ID, "type": "function", "function": {"name": "shell", "arguments": json.dumps({"command": self.server.command, "workdir": self.server.workdir, "timeout": self.server.timeout})}}]}
                finish = "tool_calls"
            chunk = {"id": f"shell-limit-{request_number}", "object": "chat.completion.chunk", "created": 1, "model": body.get("model", "fixture"), "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
            terminal = {"id": f"shell-limit-{request_number}", "object": "chat.completion.chunk", "created": 1, "model": body.get("model", "fixture"), "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]}
            wire = b"data: " + json.dumps(chunk).encode() + b"\n\n" + b"data: " + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(wire)))
            self.end_headers()
            self.wfile.write(wire)
            self.wfile.flush()
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1


class NativeShellOutputLimitTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.binary = os.environ["ROOT_PROCESS_RUST_BIN"]
        self.bun = os.environ["ROOT_PROCESS_BUN"]
        self.host = os.environ["ROOT_PROCESS_HOST"]
        self.project = Path(os.environ["ROOT_PROCESS_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_PROCESS_ARTIFACT_DIR"]).resolve()
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.token = uuid.uuid4().hex
        self.evidence_path = self.artifacts / "output-limit-evidence.json"
        self.observed = {"fixtureBefore": self._fixture_state(), "case": {"operations": [], "cleanup": []}}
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
        self.provider.workdir = str(self.project)
        self.agent = None
        self.agent_state = {"receipt": None}
        self.addCleanup(self._cleanup_agent)

    def _save(self):
        temporary = self.evidence_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.observed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.evidence_path)

    def _fixture_state(self):
        state = []
        for path in sorted([self.project, *self.project.rglob("*")]):
            relative = "." if path == self.project else path.relative_to(self.project).as_posix()
            if path.is_symlink():
                state.append({"path": relative, "type": "symlink", "target": os.readlink(path)})
            elif path.is_dir():
                state.append({"path": relative, "type": "directory"})
            else:
                data = path.read_bytes()
                state.append({"path": relative, "type": "file", **_digest(data), "mode": oct(path.stat().st_mode & 0o777)})
        return state

    def _launch(self):
        Agent = _load_public_agent()
        argv = [
            self.binary, "agent", "--db", str(self.artifacts / f"output-limit-{self.token}.db"), "--directory", str(self.project),
            "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1", "--model", "fixture",
            "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--restart-recovery", "managed",
            "--tool-policy", "shell", "--max-steps", "4", "--timeout-ms", "5000",
        ]
        process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        agent = Agent(process)
        agent.evidence_path = None
        self.agent = agent
        self.agent.stderr_thread = threading.Thread(target=lambda: [agent.stderr.append(line) for line in process.stderr], daemon=True)
        self.agent.stderr_thread.start()
        agent.wait_ready(timeout=75)
        return agent

    def _close_agent(self):
        if self.agent is None or self.agent_state["receipt"] is not None:
            return
        failures = []
        try:
            self.agent.close()
        except BaseException as error:
            failures.append(f"public Agent close raised {type(error).__name__}")
        raw_outcome = getattr(self.agent, "close_outcome", None)
        outcome = raw_outcome if isinstance(raw_outcome, dict) else {}
        reply = outcome.get("reply")
        reply = reply if isinstance(reply, dict) else {}
        handles = outcome.get("handles")
        handles = {key: value if isinstance(value, dict) else {} for key, value in handles.items()} if isinstance(handles, dict) else {}
        reader_threads = outcome.get("reader_threads")
        reader_threads = {key: value if isinstance(value, dict) else {} for key, value in reader_threads.items()} if isinstance(reader_threads, dict) else {}
        receipt = {
            "exit_code": self.agent.process.poll(),
            "close_error": failures[0] if failures else None,
            "close_outcome": {
                "method": outcome.get("method"),
                "reply": reply,
                "handles": handles,
                "reader_threads": reader_threads,
            },
        }
        self.agent_state["receipt"] = receipt
        case = self.observed["case"]
        case["cleanup"].append({"agent": {"exitCode": receipt["exit_code"], "closeError": receipt["close_error"], "closeReplyOk": reply.get("ok"), "closeMethod": outcome.get("method"), "readerThreads": reader_threads, "handles": handles}})
        if self.agent.process.poll() != 0:
            failures.append("Agent was not reaped with exit code 0")
        if outcome.get("method") != "public-close":
            failures.append("Agent did not close through the public close operation")
        if not reply.get("ok") or reply.get("result") is not None:
            failures.append("public Agent close reply was not successful with null result")
        for field in ("stdin", "stdout", "stderr"):
            if not handles.get(field, {}).get("closed"):
                failures.append(f"Agent {field} handle was not closed")
        if any(value.get("alive_after_final_join", value.get("alive_after_initial_join", False)) for value in reader_threads.values()):
            failures.append("an Agent reader thread remained alive")
        try:
            self._save()
        except BaseException as error:
            failures.append(f"Agent cleanup evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _cleanup_agent(self):
        self._close_agent()

    def _provider_snapshot(self):
        with self.provider.lock:
            return {"accepts": self.provider.accepts, "requests": list(self.provider.requests), "activeHandlers": self.provider.active_handlers}

    def _cleanup_provider_part(self, label, action):
        outcome = {"part": label, "ok": True}
        try:
            action()
        except BaseException as error:
            outcome.update({"ok": False, "error": type(error).__name__})
        self.observed["case"]["cleanup"].append(outcome)
        failures = [] if outcome["ok"] else [f"{label} failed: {outcome['error']}"]
        try:
            self._save()
        except BaseException as error:
            failures.append(f"{label} evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _shutdown_provider(self):
        if self.provider_state["started"]:
            self._cleanup_provider_part("provider.shutdown", self.provider.shutdown)

    def _join_provider_thread(self):
        def join():
            if self.provider_thread.ident is not None:
                self.provider_thread.join(timeout=10)
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                with self.provider.lock:
                    if self.provider.active_handlers == 0:
                        break
                time.sleep(0.02)
            with self.provider.lock:
                if self.provider_thread.is_alive() or self.provider.active_handlers != 0:
                    raise RuntimeError("provider listener or handler remains active")
        self._cleanup_provider_part("provider.join", join)

    def _close_provider_socket(self):
        self._cleanup_provider_part("provider.socket-close", self.provider.server_close)

    def _send(self, operation, fields=None, timeout=15):
        request = {"operation": operation, "fields": fields or {}}
        try:
            reply = self.agent.send(operation, timeout=timeout, **(fields or {}))
        except BaseException as error:
            request["reply"] = {"transportError": type(error).__name__}
            self.observed["case"]["operations"].append(request)
            try:
                self._save()
            except BaseException as capture_error:
                self.observed["case"].setdefault("captureErrors", []).append(type(capture_error).__name__)
            raise
        request["reply"] = {"ok": reply.get("ok"), "error": reply.get("error")}
        if operation == "session.history" and reply.get("ok"):
            request["reply"]["messages"] = self._summary(reply.get("result", {}).get("messages", []))
        elif "result" in reply:
            request["reply"]["result"] = reply.get("result")
        self.observed["case"]["operations"].append(request)
        self._save()
        return reply

    def _summary(self, messages):
        result = []
        for message in messages:
            summary = {"role": message.get("role")}
            for key in ("tool_call_id", "name", "itemID"):
                if key in message:
                    summary[key] = message[key]
            content = message.get("content")
            if isinstance(content, str):
                summary["content"] = _digest(content)
                if content in ("LIMIT", "continue", "LIMIT_DONE", "NEXT_DONE"):
                    summary["text"] = content
            result.append(summary)
        return result

    def _result_summary(self, result):
        return {
            "stdout": _digest(result.get("stdout", "")),
            "stdoutPrefix": result.get("stdout", "")[:16],
            "stdoutSuffix": result.get("stdout", "")[-16:],
            "stderr": _digest(result.get("stderr", "")),
            "exit": result.get("exit"),
            "signal": result.get("signal"),
            "timedOut": result.get("timedOut"),
            "cancelled": result.get("cancelled"),
            "truncated": result.get("truncated"),
        }

    def test_native_shell_truncates_stdout_at_byte_limit(self):
        case = self.observed["case"]
        command = "python3 -c 'import sys; sys.stdout.write(\"X\" * 262145 + \"\\n\")'"
        self.provider.command = command
        self.provider.workdir = str(self.project)
        self.provider.timeout = 5000
        provider_before = self._provider_snapshot()
        project_before = self._fixture_state()
        case.update({"command": command, "outputCap": OUTPUT_CAP, "projectBefore": project_before, "providerBefore": {"accepts": provider_before["accepts"], "requestCount": len(provider_before["requests"])}})
        self.observed["fixtureBefore"] = project_before
        self._save()
        agent = self._launch()
        session = "output-limit-" + self.token
        first_item = session + "-input"
        next_item = session + "-next"
        created = self._send("session.create", {"sessionID": session})
        prompted = self._send("session.prompt", {"sessionID": session, "itemID": first_item, "text": "LIMIT", "resume": False})
        resume = self._send("session.resume", {"sessionID": session}, timeout=10)
        completed = agent.until_event(lambda event: event.get("event") == "tool.completed" and event.get("sessionID") == session, timeout=15)
        result = json.loads(completed["content"])
        shell_started = next((event for event in agent.events if event.get("event") == "tool.started" and event.get("sessionID") == session and event.get("itemID") == first_item and event.get("callID") == completed.get("callID")), None)
        shell_pid = shell_started.get("pid") if shell_started else None
        shell_start_tick = _process_start_tick(shell_pid) if isinstance(shell_pid, int) else None
        output_events = [event for event in agent.events if event.get("event") == "tool.output" and event.get("sessionID") == session and event.get("callID") == completed.get("callID")]
        output_summary = {}
        for stream in ("stdout", "stderr"):
            fragments = "".join(event.get("text", "") for event in output_events if event.get("stream") == stream)
            output_summary[stream] = _digest(fragments)
        provider_after_first = self._provider_snapshot()
        history_after_first = self._send("session.history", {"sessionID": session})["result"]["messages"]
        first_history_summary = self._summary(history_after_first)
        first_provider_continuation = provider_after_first["requests"][len(provider_before["requests"]) + 1] if len(provider_after_first["requests"]) > len(provider_before["requests"]) + 1 else None
        continuation_tools = [message for message in (first_provider_continuation or {}).get("messages", []) if message.get("role") == "tool"]
        case.update({"create": created, "prompt": prompted, "resume": resume, "completed": {"event": completed.get("event"), "sessionID": completed.get("sessionID"), "itemID": completed.get("itemID"), "name": completed.get("name"), "callID": completed.get("callID"), "content": _digest(completed.get("content", ""))}, "shellProcess": {"pid": shell_pid, "startTick": shell_start_tick}, "result": self._result_summary(result), "outputEvents": output_summary, "historyAfterFirst": first_history_summary, "providerAfterFirst": {"accepts": provider_after_first["accepts"], "requestCount": len(provider_after_first["requests"]), "continuation": {"toolCallID": next((call.get("id") for msg in (first_provider_continuation or {}).get("messages", []) if msg.get("role") == "assistant" for call in msg.get("tool_calls", [])), None), "toolMessages": self._summary(continuation_tools)}}, "outputEventCount": len(output_events)})
        self._save()

        tool_history = [message for message in history_after_first if message.get("role") == "tool" and message.get("tool_call_id") == completed.get("callID")]
        first_assistant = next((message for message in reversed(history_after_first) if message.get("role") == "assistant"), None)
        next_prompt = self._send("session.prompt", {"sessionID": session, "itemID": next_item, "text": "continue", "resume": False})
        next_resume = self._send("session.resume", {"sessionID": session}, timeout=10)
        next_history_reply = None
        next_history = None
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            next_history_reply = self._send("session.history", {"sessionID": session})
            next_history = next_history_reply.get("result", {}).get("messages") if next_history_reply.get("ok") else None
            if next_history and any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE" for message in next_history):
                break
            time.sleep(0.05)
        next_provider = self._provider_snapshot()
        next_history_summary = self._summary(next_history or [])
        next_tool_count = sum(event.get("event") == "tool.started" and event.get("sessionID") == session and event.get("itemID") == next_item for event in agent.events)
        fixture_after = self._fixture_state()
        case.update({"toolHistoryCount": len(tool_history), "firstAssistantText": first_assistant.get("content") if first_assistant else None, "nextPrompt": next_prompt, "nextResume": next_resume, "nextHistoryReply": {"ok": next_history_reply.get("ok") if next_history_reply else False, "messageCount": len(next_history or [])}, "nextHistory": next_history_summary, "nextProviderRequestCount": len(next_provider["requests"]) - len(provider_after_first["requests"]), "totalProviderRequestCount": len(next_provider["requests"]) - len(provider_before["requests"]), "nextShellStartCount": next_tool_count, "fixtureAfter": fixture_after, "shellProcessReaped": shell_pid is not None and (shell_start_tick is None or _process_start_tick(shell_pid) != shell_start_tick)})
        self.observed["fixtureAfter"] = fixture_after
        self._save()

        self._close_agent()
        close_receipt = self.agent_state["receipt"]
        case["agentClose"] = {"exitCode": close_receipt.get("exit_code"), "method": (close_receipt.get("close_outcome") or {}).get("method"), "closeReply": (close_receipt.get("close_outcome") or {}).get("reply"), "readerThreads": (close_receipt.get("close_outcome") or {}).get("reader_threads"), "handles": (close_receipt.get("close_outcome") or {}).get("handles")}
        provider_after_close = self._provider_snapshot()
        case["providerAfterClose"] = {"accepts": provider_after_close["accepts"], "requestCount": len(provider_after_close["requests"]), "activeHandlers": provider_after_close["activeHandlers"]}
        self._save()

        expected_stdout = "X" * OUTPUT_CAP
        self.assertTrue(created.get("ok"))
        self.assertTrue(resume.get("ok"))
        self.assertIn("callID", completed)
        self.assertEqual(completed.get("sessionID"), session)
        self.assertEqual(completed.get("itemID"), first_item)
        self.assertEqual(completed.get("name"), "shell")
        self.assertEqual(result, {"stdout": expected_stdout, "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": True})
        self.assertEqual(output_summary["stdout"], _digest(expected_stdout))
        self.assertEqual(output_summary["stderr"], _digest(""))
        self.assertEqual(len(tool_history), 1)
        self.assertEqual(tool_history[0].get("tool_call_id"), completed.get("callID"))
        self.assertEqual(tool_history[0].get("content"), completed.get("content"))
        self.assertEqual(len([message for message in history_after_first if message.get("role") == "tool" and message.get("tool_call_id") == completed.get("callID")]), 1)
        self.assertEqual(first_assistant.get("content"), "LIMIT_DONE")
        self.assertEqual(case["providerAfterFirst"]["requestCount"], 2)
        self.assertEqual(case["providerAfterFirst"]["continuation"]["toolCallID"], completed.get("callID"))
        self.assertEqual(len(continuation_tools), 1)
        self.assertEqual(continuation_tools[0].get("tool_call_id"), completed.get("callID"))
        self.assertEqual(continuation_tools[0].get("content"), completed.get("content"))
        self.assertEqual(next_prompt.get("ok"), True)
        self.assertEqual(next_resume.get("ok"), True)
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE" for message in next_history))
        self.assertEqual(case["nextProviderRequestCount"], 1)
        self.assertEqual(case["totalProviderRequestCount"], 3)
        self.assertEqual(case["nextShellStartCount"], 0)
        self.assertTrue(case["shellProcessReaped"])
        self.assertEqual(fixture_after, project_before)
        self.assertEqual(close_receipt.get("exit_code"), 0)
        self.assertEqual((close_receipt.get("close_outcome") or {}).get("method"), "public-close")
        self.assertTrue((close_receipt.get("close_outcome") or {}).get("reply", {}).get("ok"))
        self.assertIsNone((close_receipt.get("close_outcome") or {}).get("reply", {}).get("result"))
        self.assertTrue(all(value.get("closed") for value in (close_receipt.get("close_outcome") or {}).get("handles", {}).values()))
        self.assertTrue(all(not value.get("alive_after_final_join", value.get("alive_after_initial_join", False)) for value in (close_receipt.get("close_outcome") or {}).get("reader_threads", {}).values()))
        self.assertEqual(case["providerAfterClose"]["requestCount"], case["totalProviderRequestCount"])
        self.assertEqual(case["providerAfterClose"]["activeHandlers"], 0)
        self.assertEqual(case["providerAfterClose"]["accepts"], provider_after_first["accepts"] + 1)


if __name__ == "__main__":
    unittest.main()
