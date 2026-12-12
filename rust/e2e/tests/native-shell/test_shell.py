"""Public JSONL integration coverage for native shell tool execution.

The coordinator supplies the built executable and bridge paths. This module
uses only the public JSONL protocol and a deterministic loopback SSE provider.
"""

from __future__ import annotations

import http.server
import hashlib
import json
import os
import shlex
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path


VALUE = "native-shell-fixture"
CAP = 262144


class Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address):
        super().__init__(address, ProviderHandler)
        self.requests = []
        self.lock = threading.Lock()


class ProviderHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        request = json.loads(body)
        with self.server.lock:
            self.server.requests.append(request)
        messages = request.get("messages", [])
        continuation = any(message.get("role") == "tool" for message in messages)
        latest_user = next((message.get("content") for message in reversed(messages) if message.get("role") == "user"), None)
        next_root = latest_user == "continue"
        if continuation or next_root:
            text = "NEXT_DONE" if next_root else "CASE_DONE"
            response = [
                {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ]
        elif not next_root:
            response = [
                {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "shell-call", "type": "function", "function": {"name": "shell", "arguments": ""}}]}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "function": {"arguments": json.dumps({"command": self.server.command, "workdir": self.server.workdir, "timeout": self.server.timeout})}}]}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            ]
        else:
            response = [
                {"choices": [{"index": 0, "delta": {"content": "CASE_DONE"}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ]
        data = b"".join(b"data: " + json.dumps(chunk).encode() + b"\r\n\r\n" for chunk in response) + b"data: [DONE]\r\n\r\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass


class Agent:
    def __init__(self, process):
        self.process = process
        self.next_id = 0
        self.events = []
        self.replies = []
        self.operations = []
        self.evidence_path = None
        self.condition = threading.Condition()
        self.pending = {}
        self.stderr = []
        self.event_times = []
        self.write_lock = threading.Lock()
        self.ready = None
        self.ready_wait = None
        self.dispatcher_error = None
        self.eof = False
        self.close_called = False
        self.cleanup_done = False
        self.close_outcome = {"attempted": False}
        self.reader_thread = threading.Thread(target=self.read_lines, daemon=True)
        self.stderr_thread = None
        self.watch_output = None
        self.live_progress = None
        self.reader_thread.start()

    def read_lines(self):
        try:
            for line in self.process.stdout:
                received_at = time.monotonic()
                value = json.loads(line)
                with self.condition:
                    if value.get("event") == "ready":
                        self.ready = value
                    elif "event" in value:
                        self.events.append(value)
                        self.event_times.append(received_at)
                        if self.live_progress is None and self.watch_output and value.get("event") == "tool.output" and value.get("sessionID") == self.watch_output["sessionID"] and value.get("stream") == "stdout" and self.watch_output["text"] in value.get("text", ""):
                            started = next((event for event in self.events if event.get("event") == "tool.started" and event.get("sessionID") == value.get("sessionID") and event.get("callID") == value.get("callID")), None)
                            if started:
                                self.live_progress = self.observe_owned_pid(started.get("pid"), received_at)
                    elif "id" in value:
                        self.replies.append(value)
                        self.pending[value["id"]] = value
                    self.save()
                    self.condition.notify_all()
        except (json.JSONDecodeError, OSError) as error:
            with self.condition:
                self.dispatcher_error = str(error)
                self.condition.notify_all()
        finally:
            with self.condition:
                self.eof = True
                self.save()
                self.condition.notify_all()

    def wait_ready(self, timeout=75):
        started_at = time.monotonic()
        deadline = time.monotonic() + timeout
        with self.condition:
            while self.ready is None and self.dispatcher_error is None and not self.eof and time.monotonic() < deadline:
                self.condition.wait(max(0.01, deadline - time.monotonic()))
            if self.ready is None:
                self.ready_wait = {"ok": False, "error": self.dispatcher_error or "stdout closed or readiness deadline expired", "elapsed_seconds": time.monotonic() - started_at}
                self.save()
                raise TimeoutError(f"agent did not become ready: {self.ready_wait['error']}")
            self.ready_wait = {"ok": True, "elapsed_seconds": time.monotonic() - started_at}
            self.save()
            return self.ready

    def save(self):
        if self.evidence_path:
            with self.condition:
                self.evidence_path.write_text(json.dumps({"ready": self.ready, "ready_wait": self.ready_wait, "operations": self.operations, "replies": self.replies, "events": self.events, "event_arrival_seconds": self.event_times, "live_progress": self.live_progress, "exit_code": self.process.poll(), "stderr": "".join(self.stderr), "close_outcome": self.close_outcome}, indent=2) + "\n")

    @staticmethod
    def observe_owned_pid(pid, received_at):
        observation = {"pid": pid, "received_at": received_at, "alive": False, "non_zombie": False}
        if not isinstance(pid, int):
            return observation
        try:
            os.kill(pid, 0)
            state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
            observation["alive"] = True
            observation["state"] = state
            observation["non_zombie"] = state != "Z"
        except (OSError, IndexError):
            pass
        return observation

    def send(self, op, timeout=15, **fields):
        with self.write_lock:
            self.next_id += 1
            request = {"id": self.next_id, "op": op, **fields}
            with self.condition:
                self.operations.append(request)
                self.save()
            self.process.stdin.write(json.dumps(request) + "\n")
            self.process.stdin.flush()
        deadline = time.monotonic() + timeout
        with self.condition:
            while request["id"] not in self.pending and time.monotonic() < deadline:
                self.condition.wait(max(0.01, deadline - time.monotonic()))
            if request["id"] not in self.pending:
                raise TimeoutError(f"no public reply for operation {op}")
            return self.pending.pop(request["id"])

    def until_event(self, predicate, timeout=15):
        deadline = time.monotonic() + timeout
        with self.condition:
            while time.monotonic() < deadline:
                for event in self.events:
                    if predicate(event):
                        return event
                self.condition.wait(max(0.01, deadline - time.monotonic()))
        raise TimeoutError("public event was not observed")

    def close(self):
        if self.cleanup_done and self.process.poll() is not None:
            self.save()
            return
        already_attempted = self.close_called
        self.close_called = True
        deadline = time.monotonic() + 10
        started_at = time.monotonic()
        self.close_outcome = {"attempted": True, "request_sent": False, "reply": None, "exit_code": self.process.poll(), "method": "already-exited" if self.process.poll() is not None else None, "reader_threads": {}, "handles": {}}
        if self.process.poll() is None:
            if not already_attempted:
                try:
                    self.close_outcome["request_sent"] = True
                    self.close_outcome["reply"] = self.send("close", timeout=7.5)
                except Exception:
                    self.close_outcome["reply"] = "no public close reply"
            try:
                self.process.wait(timeout=max(0.01, deadline - time.monotonic() - 0.6))
                if self.close_outcome["method"] is None:
                    self.close_outcome["method"] = "public-close" if isinstance(self.close_outcome["reply"], dict) and self.close_outcome["reply"].get("ok") else "exited-after-close-attempt"
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.close_outcome["method"] = "killed-after-close-deadline"
                try:
                    self.process.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    self.close_outcome["method"] = "kill-issued-reap-pending"
        for name, thread in (("stdout_dispatcher", self.reader_thread), ("stderr_reader", self.stderr_thread)):
            if thread:
                thread.join(timeout=min(0.1, max(0, deadline - time.monotonic())))
                self.close_outcome["reader_threads"][name] = {"alive_after_initial_join": thread.is_alive()}
        for name in ("stdin", "stdout", "stderr"):
            handle = getattr(self.process, name)
            try:
                handle.close()
                self.close_outcome["handles"][name] = {"closed": handle.closed}
            except (OSError, ValueError) as error:
                self.close_outcome["handles"][name] = {"closed": handle.closed, "error": str(error)}
        for name, thread in (("stdout_dispatcher", self.reader_thread), ("stderr_reader", self.stderr_thread)):
            if thread and thread.is_alive():
                thread.join(timeout=min(0.1, max(0, deadline - time.monotonic())))
                self.close_outcome["reader_threads"][name]["alive_after_final_join"] = thread.is_alive()
        for name in ("stdin", "stdout", "stderr"):
            handle = getattr(self.process, name)
            if not handle.closed:
                try:
                    handle.close()
                    self.close_outcome["handles"][name]["closed_after_retry"] = handle.closed
                except (OSError, ValueError) as error:
                    self.close_outcome["handles"][name]["retry_error"] = str(error)
        self.close_outcome["exit_code"] = self.process.poll()
        self.close_outcome["elapsed_seconds"] = time.monotonic() - started_at
        self.cleanup_done = True
        self.save()


class NativeShellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = os.environ["ROOT_SHELL_RUST_BIN"]
        cls.bun = os.environ["ROOT_SHELL_BUN"]
        cls.host = os.environ["ROOT_SHELL_HOST"]
        cls.artifacts = Path(os.environ["ROOT_SHELL_ARTIFACT_DIR"])
        cls.artifacts.mkdir(parents=True, exist_ok=True)
        cls.comparison = cls.artifacts / "comparison-project"
        cls.comparison.mkdir(parents=True, exist_ok=True)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="native-shell-")
        self.root = Path(self.temp.name)
        self.project = self.comparison
        self.server = Provider(("127.0.0.1", 0))
        self.server.command = "printf 'NEXT_DONE\\n'"
        self.server.cwd = str(self.project)
        self.server.workdir = str(self.project)
        self.server.timeout = 5000
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.agent = None
        self.agents = []
        self.launch_count = 0
        self.case_records = []
        self.outcome_captures = {}

    def tearDown(self):
        for agent in self.agents:
            agent.close()
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def launch(self, policy="shell", environment=None):
        self.launch_count += 1
        argv = [self.binary, "agent", "--db", str(self.root / f"state-{self.launch_count}.sqlite"), "--directory", str(self.project), "--base-url", f"http://127.0.0.1:{self.server.server_port}/v1", "--model", "fixture", "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", policy, "--max-steps", "4", "--timeout-ms", "5000"]
        process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1, env={**os.environ, "BASH_TEST_VALUE": VALUE, **(environment or {})})
        agent = Agent(process)
        agent.evidence_path = self.artifacts / f"native-{id(process)}-operations.json"
        self.agents.append(agent)
        self.agent = agent
        agent.stderr_thread = threading.Thread(target=lambda: [agent.stderr.append(line) for line in process.stderr], daemon=True)
        agent.stderr_thread.start()
        ready = agent.wait_ready(timeout=75)
        self.assertEqual(ready, {"event": "ready", "protocol": "m2a/2"})
        return agent

    def scenario(self, case, command, expected, timeout=5000, cwd=None):
        agent = self.agent
        self.server.command = command
        self.server.cwd = str(cwd or self.project)
        self.server.workdir = self.server.cwd
        self.server.timeout = timeout
        requests_before = len(self.server.requests)
        agent.send("session.create", sessionID=case)
        agent.send("session.prompt", sessionID=case, itemID=f"{case}-input", text=case, resume=False)
        resume = agent.send("session.resume", sessionID=case, timeout=10)
        self.assertTrue(resume["ok"])
        completed = agent.until_event(lambda e: e.get("event") == "tool.completed" and e.get("sessionID") == case, timeout=12)
        self.assertEqual(completed.get("name"), "shell")
        started = next((e for e in agent.events if e.get("event") == "tool.started" and e.get("sessionID") == case and e.get("callID") == completed.get("callID")), None)
        self.assertIsNotNone(started)
        self.assertIsInstance(started.get("pid"), int)
        self.assertEqual(started.get("itemID"), f"{case}-input")
        result = json.loads(completed["content"])
        capture = {"case": case, "completed": completed, "result": result, "provider_requests": self.server.requests[requests_before:]}
        self.record_outcome_capture(case, capture)
        self.record_case({"case": case, "command": command, "cwd": self.server.cwd, "timeout": timeout, "expected_markers": [], "native": result})
        outputs = [e for e in agent.events if e.get("event") == "tool.output" and e.get("sessionID") == case and e.get("callID") == completed.get("callID")]
        self.assertEqual("".join(e.get("text", "") for e in outputs if e.get("stream") == "stdout"), result["stdout"])
        self.assertEqual("".join(e.get("text", "") for e in outputs if e.get("stream") == "stderr"), result["stderr"])
        self.assertTrue(all(e.get("itemID") == completed.get("itemID") and e.get("name") == "shell" for e in outputs))
        for key, value in expected.items():
            self.assertEqual(result.get(key), value, f"{case}: {key}")
        provider_requests = self.server.requests[requests_before:]
        history = agent.send("session.history", sessionID=case)["result"]["messages"]
        capture.update({"provider_requests": provider_requests, "history": history})
        self.record_outcome_capture(case, capture)
        try:
            self.assertEqual(len(provider_requests), 2)
            followup = provider_requests[1] if len(provider_requests) > 1 else None
            self.assertIsNotNone(followup, f"{case}: continuation request omitted")
            continuation_tools = [message for message in followup.get("messages", []) if message.get("role") == "tool"]
            self.assertEqual(len(continuation_tools), 1)
            self.assertEqual(continuation_tools[0].get("tool_call_id"), completed.get("callID"))
            self.assertEqual(continuation_tools[0].get("content"), completed.get("content"))
            history_tools = [message for message in history if message.get("role") == "tool"]
            matching_history_tools = [message for message in history_tools if message.get("tool_call_id") == completed.get("callID")]
            self.assertEqual(len(matching_history_tools), 1)
            self.assertEqual(matching_history_tools[0].get("content"), completed.get("content"))
        except Exception as error:
            capture["assertion_error"] = str(error)
            try:
                self.record_outcome_capture(case, capture)
            except Exception:
                pass
            raise
        return completed, result

    def record_case(self, case, current=None, environment=None):
        case.setdefault("expected_stdout", case.get("native", {}).get("stdout", ""))
        case.setdefault("expected_stderr", case.get("native", {}).get("stderr", ""))
        case["arguments"] = {"command": case["command"], "cwd": case["cwd"], "timeout": case["timeout"]}
        case["environment"] = environment or {"BASH_TEST_VALUE": VALUE}
        prior = next((index for index, value in enumerate(self.case_records) if value["case"] == case["case"]), None)
        if prior is None:
            self.case_records.append(case)
        else:
            self.case_records[prior] = case
        current = current or self.agent
        payload = {"cases": self.case_records, "synthetic_environment": environment or {"BASH_TEST_VALUE": VALUE}, "native_tool_observations": [e for e in current.events if e.get("event", "").startswith("tool.")], "native_operations": current.operations, "outcome03_public_captures": self.outcome_captures}
        (self.artifacts / "original-comparison-inputs.json").write_text(json.dumps(payload, indent=2) + "\n")

    def record_outcome_capture(self, case, capture):
        self.outcome_captures[case] = capture
        payload = {"cases": self.case_records, "synthetic_environment": {"BASH_TEST_VALUE": VALUE}, "native_tool_observations": [e for e in self.agent.events if e.get("event", "").startswith("tool.")], "native_operations": self.agent.operations, "outcome03_public_captures": self.outcome_captures}
        (self.artifacts / "original-comparison-inputs.json").write_text(json.dumps(payload, indent=2) + "\n")

    def run_recorded_success(self, case, command, expected_stdout, cwd, environment=None, expected_markers=(), expected_stderr="", setup_agent=None, resume_action=None, early_receipt=None):
        agent = self.launch(environment=environment)
        if setup_agent:
            setup_agent(agent)
        self.server.command = command
        self.server.cwd = str(cwd)
        self.server.workdir = str(cwd)
        self.server.timeout = 5000
        requests_before = len(self.server.requests)
        project_before = {
            str(path.relative_to(self.project)): (
                {"type": "symlink", "target": os.readlink(path)}
                if path.is_symlink()
                else {"type": "directory"}
                if path.is_dir()
                else {"type": "file", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                if path.is_file()
                else {"type": "other"}
            )
            for path in sorted(self.project.rglob("*"))
        }
        observations = {"case": case, "command": command, "cwd": str(cwd), "timeout": 5000, "expected_stdout": expected_stdout, "expected_stderr": expected_stderr, "expected_markers": list(expected_markers), "native": {"project_before": project_before, "early_receipt": early_receipt}}
        completed = result = history = resume = continuation = None
        primary_error = None
        secondary_errors = []
        provider_outcome = {"shutdown": None, "server_close": None, "thread_joined": False}
        try:
            self.record_case(observations, environment=environment)
            agent.send("session.create", sessionID=case)
            agent.send("session.prompt", sessionID=case, itemID=f"{case}-input", text=case, resume=False)
            resume = resume_action(agent, case) if resume_action else agent.send("session.resume", sessionID=case, timeout=10)
            completed = agent.until_event(lambda event: event.get("event") == "tool.completed" and event.get("sessionID") == case, timeout=12)
            result = json.loads(completed["content"])
            requests = self.server.requests[requests_before:]
            continuation = requests[1] if len(requests) > 1 else None
            history = agent.send("session.history", sessionID=case)["result"]["messages"]
            outputs = [event for event in agent.events if event.get("event") == "tool.output" and event.get("sessionID") == case and event.get("callID") == completed.get("callID")]
            project_after = {
                str(path.relative_to(self.project)): (
                    {"type": "symlink", "target": os.readlink(path)}
                    if path.is_symlink()
                    else {"type": "directory"}
                    if path.is_dir()
                    else {"type": "file", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                    if path.is_file()
                    else {"type": "other"}
                )
                for path in sorted(self.project.rglob("*"))
            }
            tool_messages = [message for message in history if message.get("role") == "tool" and message.get("tool_call_id") == completed.get("callID")]
            continuation_tool_messages = [message for message in continuation.get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == completed.get("callID")] if continuation else []
            final_assistant = next((message for message in reversed(history) if message.get("role") == "assistant"), None)
            observations["native"] = {"result": result, "completed": completed, "outputs": outputs, "history": history, "provider_requests": requests, "resume": resume, "history_tool_messages": tool_messages, "continuation_tool_messages": continuation_tool_messages, "final_assistant": final_assistant, "project_before": project_before, "project_after": project_after, "early_receipt": early_receipt}
            self.record_case(observations, environment=environment)
        except Exception as error:
            primary_error = error
            observations["native"].update({"completed": completed, "result": result, "history": history, "provider_requests": self.server.requests[requests_before:], "resume": resume, "error": str(error)})
            try:
                observations["native"]["project_after"] = {
                    str(path.relative_to(self.project)): (
                        {"type": "symlink", "target": os.readlink(path)}
                        if path.is_symlink()
                        else {"type": "directory"}
                        if path.is_dir()
                        else {"type": "file", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                        if path.is_file()
                        else {"type": "other"}
                    )
                    for path in sorted(self.project.rglob("*"))
                }
            except Exception as snapshot_error:
                secondary_errors.append(f"failure snapshot: {snapshot_error}")
            try:
                self.record_case(observations, environment=environment)
            except Exception as persist_error:
                secondary_errors.append(f"evidence persistence: {persist_error}")
        finally:
            try:
                agent.close()
            except Exception as error:
                secondary_errors.append(f"agent close: {error}")
            observations["native"]["close_outcome"] = agent.close_outcome
            observations["native"]["process_exit_code"] = agent.process.poll()
            try:
                self.server.shutdown()
                provider_outcome["shutdown"] = True
                self.server.shutdown = lambda: None
            except Exception as error:
                provider_outcome["shutdown"] = {"error": str(error)}
                secondary_errors.append(f"provider shutdown: {error}")
            try:
                self.server.server_close()
                provider_outcome["server_close"] = True
                self.server.server_close = lambda: None
            except Exception as error:
                provider_outcome["server_close"] = {"error": str(error)}
                secondary_errors.append(f"provider server_close: {error}")
            try:
                self.thread.join(timeout=5)
                provider_outcome["thread_joined"] = not self.thread.is_alive()
                if not provider_outcome["thread_joined"]:
                    secondary_errors.append("provider thread remained alive after join")
            except Exception as error:
                secondary_errors.append(f"provider thread join: {error}")
            observations["native"]["provider_close_outcome"] = provider_outcome
            observations["native"]["agent_reader_threads"] = agent.close_outcome.get("reader_threads", {})
            if early_receipt is not None:
                try:
                    Path(early_receipt["marker_path"]).unlink(missing_ok=True)
                    early_receipt["marker_removed"] = not Path(early_receipt["marker_path"]).exists()
                except Exception as marker_error:
                    early_receipt["marker_cleanup_error"] = str(marker_error)
                    secondary_errors.append(f"marker cleanup: {marker_error}")
                early_receipt["worker_joined"] = early_receipt.get("worker_joined", False)
                early_receipt["agent_closed"] = agent.process.poll() is not None and agent.close_outcome.get("exit_code") == 0
                early_receipt["provider_closed"] = provider_outcome == {"shutdown": True, "server_close": True, "thread_joined": True}
                observations["native"]["early_receipt"] = early_receipt
            observations["native"]["secondary_errors"] = secondary_errors
            try:
                self.record_case(observations, environment=environment)
            except Exception as error:
                secondary_errors.append(f"final evidence persistence: {error}")
                if primary_error is None:
                    primary_error = error
        if primary_error is not None:
            raise primary_error
        if secondary_errors:
            self.fail("cleanup or evidence persistence failed: " + "; ".join(secondary_errors))
        self.assertTrue(resume["ok"])
        self.assertEqual(completed.get("name"), "shell")
        self.assertEqual(completed.get("itemID"), f"{case}-input")
        self.assertEqual(completed.get("callID"), "shell-call")
        self.assertEqual(result, {"stdout": expected_stdout, "stderr": expected_stderr, "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        self.assertEqual("".join(event.get("text", "") for event in observations["native"]["outputs"] if event.get("stream") == "stdout"), expected_stdout)
        self.assertEqual("".join(event.get("text", "") for event in observations["native"]["outputs"] if event.get("stream") == "stderr"), expected_stderr)
        self.assertTrue(all(event.get("itemID") == completed.get("itemID") and event.get("name") == "shell" and event.get("callID") == completed.get("callID") for event in observations["native"]["outputs"]))
        self.assertEqual(len(observations["native"]["provider_requests"]), 2)
        self.assertEqual(len(observations["native"]["history_tool_messages"]), 1)
        self.assertEqual(observations["native"]["history_tool_messages"][0].get("content"), completed.get("content"))
        self.assertEqual(len(observations["native"]["continuation_tool_messages"]), 1)
        self.assertEqual(observations["native"]["continuation_tool_messages"][0].get("content"), completed.get("content"))
        self.assertEqual(observations["native"]["final_assistant"].get("content"), "CASE_DONE")
        self.assertEqual(observations["native"]["project_after"], project_before)
        self.assertEqual(agent.close_outcome.get("reply", {}).get("ok"), True)
        self.assertIsNone(agent.close_outcome["reply"].get("result"))
        self.assertEqual(agent.close_outcome.get("exit_code"), 0)
        self.assertLessEqual(agent.close_outcome.get("elapsed_seconds", float("inf")), 10)
        self.assertTrue(all(value.get("closed") for value in agent.close_outcome["handles"].values()))
        self.assertTrue(all(not value.get("alive_after_final_join", value.get("alive_after_initial_join", False)) for value in agent.close_outcome["reader_threads"].values()))
        self.assertEqual(provider_outcome, {"shutdown": True, "server_close": True, "thread_joined": True})
        return observations["native"]

    def next_text(self, case):
        self.server.command = "printf 'NEXT_DONE\\n'"
        agent = self.agent
        agent.send("session.prompt", sessionID=case, itemID=f"{case}-next", text="continue", resume=False)
        before = len(self.server.requests)
        resume = agent.send("session.resume", sessionID=case, timeout=10)
        self.assertTrue(resume["ok"])
        self.assertEqual(len(self.server.requests) - before, 1)
        self.assertEqual(next((m.get("content") for m in reversed(self.server.requests[-1]["messages"]) if m.get("role") == "user"), None), "continue")
        self.assertEqual(agent.process.poll(), None)
        history = agent.send("session.history", sessionID=case)["result"]["messages"]
        input_index = next(index for index, message in enumerate(history) if message.get("role") == "user" and message.get("itemID") == f"{case}-next")
        self.assertTrue(any(message.get("role") == "assistant" and "NEXT_DONE" in message.get("content", "") for message in history[input_index + 1 :]))
        self.assertTrue(any(message.get("role") == "tool" for message in history))

    def test_shell_pwd_uses_requested_working_directory(self):
        agent = self.launch()
        case = "cwd"
        work = self.comparison / "cwd-work"
        work.mkdir(exist_ok=True)
        fixture_file = work / "preserved.txt"
        fixture_link = work / "preserved-link"
        if fixture_file.exists():
            if fixture_file.read_bytes() != b"cwd fixture\n":
                raise AssertionError("cwd fixture file has unexpected contents")
        else:
            fixture_file.write_bytes(b"cwd fixture\n")
        if fixture_link.is_symlink():
            if os.readlink(fixture_link) != fixture_file.name:
                raise AssertionError("cwd fixture symlink has unexpected target")
        elif fixture_link.exists():
            raise AssertionError("cwd fixture link path is not a symlink")
        else:
            fixture_link.symlink_to(fixture_file.name)
        command = "pwd"
        expected_stdout = f"{work}\n"
        self.server.command = command
        self.server.cwd = str(work)
        self.server.workdir = str(work)
        self.server.timeout = 5000
        requests_before = len(self.server.requests)
        def snapshot_project():
            snapshot = {}
            for path in sorted(self.project.rglob("*")):
                relative = str(path.relative_to(self.project))
                if path.is_symlink():
                    snapshot[relative] = {"type": "symlink", "target": os.readlink(path)}
                elif path.is_dir():
                    snapshot[relative] = {"type": "directory"}
                elif path.is_file():
                    snapshot[relative] = {"type": "file", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                else:
                    snapshot[relative] = {"type": "other"}
            return snapshot

        project_before = snapshot_project()
        observations = {"case": case, "command": command, "cwd": str(work), "timeout": 5000, "expected_stdout": expected_stdout, "expected_stderr": "", "expected_markers": [str(work)], "native": {"project_before": project_before}}
        completed = None
        result = None
        history = None
        continuation = None
        resume = None
        primary_error = None
        secondary_errors = []
        try:
            self.record_case(observations)
            agent.send("session.create", sessionID=case)
            agent.send("session.prompt", sessionID=case, itemID=f"{case}-input", text=case, resume=False)
            resume = agent.send("session.resume", sessionID=case, timeout=10)
            completed = agent.until_event(lambda event: event.get("event") == "tool.completed" and event.get("sessionID") == case, timeout=12)
            result = json.loads(completed["content"])
            requests = self.server.requests[requests_before:]
            continuation = requests[1] if len(requests) > 1 else None
            history = agent.send("session.history", sessionID=case)["result"]["messages"]
            outputs = [event for event in agent.events if event.get("event") == "tool.output" and event.get("sessionID") == case and event.get("callID") == completed.get("callID")]
            project_after = snapshot_project()
            tool_messages = [message for message in history if message.get("role") == "tool" and message.get("tool_call_id") == "shell-call"]
            continuation_tool_messages = [message for message in continuation.get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == "shell-call"] if continuation else []
            final_assistant = next((message for message in reversed(history) if message.get("role") == "assistant"), None)
            observations["native"] = {"result": result, "completed": completed, "outputs": outputs, "history": history, "provider_requests": requests, "resume": resume, "history_tool_messages": tool_messages, "continuation_tool_messages": continuation_tool_messages, "final_assistant": final_assistant, "project_before": project_before, "project_after": project_after}
            self.record_case(observations)
        except Exception as error:
            primary_error = error
            try:
                project_after = snapshot_project()
            except Exception as snapshot_error:
                project_after = {"error": str(snapshot_error)}
                secondary_errors.append(f"failure snapshot: {snapshot_error}")
            observations["native"].update({"completed": completed, "history": history, "provider_requests": self.server.requests[requests_before:], "resume": resume, "project_after": project_after, "error": str(error)})
            try:
                self.record_case(observations)
            except Exception as persist_error:
                secondary_errors.append(f"evidence persistence: {persist_error}")
        finally:
            try:
                agent.close()
            except Exception as error:
                secondary_errors.append(f"agent close: {error}")
            observations["native"]["close_outcome"] = agent.close_outcome
            observations["native"]["process_exit_code"] = agent.process.poll()
            provider_outcome = {"shutdown": None, "server_close": None, "thread_joined": False}
            try:
                self.server.shutdown()
                provider_outcome["shutdown"] = True
                # tearDown also calls shutdown; keep this completed cleanup idempotent.
                self.server.shutdown = lambda: None
            except Exception as error:
                provider_outcome["shutdown"] = {"error": str(error)}
                secondary_errors.append(f"provider shutdown: {error}")
            try:
                self.server.server_close()
                provider_outcome["server_close"] = True
                self.server.server_close = lambda: None
            except Exception as error:
                provider_outcome["server_close"] = {"error": str(error)}
                secondary_errors.append(f"provider server_close: {error}")
            try:
                self.thread.join(timeout=5)
                provider_outcome["thread_joined"] = not self.thread.is_alive()
                if not provider_outcome["thread_joined"]:
                    secondary_errors.append("provider thread remained alive after join")
            except Exception as error:
                provider_outcome["thread_join_error"] = str(error)
                secondary_errors.append(f"provider thread join: {error}")
            observations["native"]["provider_close_outcome"] = provider_outcome
            observations["native"]["agent_reader_threads"] = agent.close_outcome.get("reader_threads", {})
            observations["native"]["secondary_errors"] = secondary_errors
            try:
                self.record_case(observations)
            except Exception as error:
                secondary_errors.append(f"final evidence persistence: {error}")
                if primary_error is None:
                    primary_error = error

        if primary_error is not None:
            raise primary_error
        if secondary_errors:
            self.fail("cleanup or evidence persistence failed: " + "; ".join(secondary_errors))
        self.assertTrue(resume["ok"])
        self.assertEqual(completed.get("name"), "shell")
        self.assertEqual(completed.get("itemID"), f"{case}-input")
        self.assertEqual(completed.get("callID"), "shell-call")
        self.assertEqual(result, {"stdout": expected_stdout, "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        self.assertEqual("".join(event.get("text", "") for event in observations["native"]["outputs"] if event.get("stream") == "stdout"), expected_stdout)
        self.assertEqual("".join(event.get("text", "") for event in observations["native"]["outputs"] if event.get("stream") == "stderr"), "")
        self.assertTrue(all(event.get("itemID") == completed.get("itemID") and event.get("name") == "shell" for event in observations["native"]["outputs"]))
        self.assertEqual(len(observations["native"]["provider_requests"]), 2)
        self.assertNotIn("shell-call", json.dumps(observations["native"]["provider_requests"][0]))
        self.assertIsNotNone(continuation)
        self.assertEqual(len(observations["native"]["history_tool_messages"]), 1)
        self.assertEqual(observations["native"]["history_tool_messages"][0].get("content"), completed.get("content"))
        self.assertEqual(len(observations["native"]["continuation_tool_messages"]), 1)
        self.assertEqual(observations["native"]["continuation_tool_messages"][0].get("content"), completed.get("content"))
        self.assertEqual(observations["native"]["final_assistant"].get("content"), "CASE_DONE")
        self.assertEqual(observations["native"]["project_after"], project_before)
        self.assertEqual(agent.close_outcome.get("reply", {}).get("ok"), True)
        self.assertIsNone(agent.close_outcome["reply"].get("result"))
        self.assertEqual(agent.close_outcome.get("exit_code"), 0)
        self.assertLessEqual(agent.close_outcome.get("elapsed_seconds", float("inf")), 10)
        self.assertTrue(all(value.get("closed") for value in agent.close_outcome["handles"].values()))
        self.assertTrue(all(not value.get("alive_after_final_join", value.get("alive_after_initial_join", False)) for value in agent.close_outcome["reader_threads"].values()))
        self.assertEqual(observations["native"]["provider_close_outcome"], {"shutdown": True, "server_close": True, "thread_joined": True})

    def test_native_shell_public_scenarios(self):
        agent = self.launch()
        cases = []
        try:
            work = self.comparison / "success-work"
            work.mkdir(exist_ok=True)
            success_cmd = "python3 -c \"import os,sys,time; sys.stderr.write('E'*131072); sys.stderr.flush(); print('OUT'); print(os.getcwd()); print(os.environ['BASH_TEST_VALUE']); print('EOF' if sys.stdin.read() == '' else 'NOT_EOF'); sys.stdout.flush(); os.write(1,bytes([0xD0])); time.sleep(.15); os.write(1,bytes([0xAF,0x0A])); time.sleep(.3); print('LAST')\""
            agent.watch_output = {"sessionID": "success", "text": "OUT"}
            completed, result = self.scenario("success", success_cmd, {"exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False}, cwd=work)
            self.assertEqual(result["stdout"], f"OUT\n{work}\n{VALUE}\nEOF\nЯ\nLAST\n")
            self.assertEqual(result["stderr"], "E" * 131072)
            output_events = [e for e in agent.events if e.get("event") == "tool.output" and e.get("sessionID") == "success"]
            self.assertTrue(any(e.get("stream") == "stdout" for e in output_events))
            self.assertTrue(any(e.get("stream") == "stderr" for e in output_events))
            completion_index = agent.events.index(completed)
            self.assertTrue(all(agent.events.index(event) < completion_index for event in output_events))
            self.assertTrue(all(event.get("itemID") == completed.get("itemID") and event.get("callID") == completed.get("callID") for event in output_events))
            out_index = next(index for index, event in enumerate(agent.events) if event.get("event") == "tool.output" and event.get("sessionID") == "success" and event.get("stream") == "stdout" and "OUT" in event.get("text", ""))
            last_index = next(index for index, event in enumerate(agent.events) if event.get("event") == "tool.output" and event.get("sessionID") == "success" and event.get("stream") == "stdout" and "LAST" in event.get("text", ""))
            self.assertLess(out_index, last_index)
            started = next(event for event in agent.events if event.get("event") == "tool.started" and event.get("sessionID") == "success" and event.get("callID") == completed.get("callID"))
            self.assertIsNotNone(agent.live_progress)
            self.assertEqual(agent.live_progress["pid"], started["pid"])
            self.assertTrue(agent.live_progress["alive"])
            self.assertTrue(agent.live_progress["non_zombie"])
            cases.append({"case": "success", "command": success_cmd, "cwd": str(work), "timeout": 5000, "expected_markers": ["OUT", "LAST", "EOF", "Я", VALUE], "native": result})
            self.record_case(cases[-1])
            self.next_text("success")

            cmd = "printf 'BEFORE\\n'; printf 'ERR7\\n' >&2; exit 7"
            _, result = self.scenario("exit7", cmd, {"stdout": "BEFORE\n", "stderr": "ERR7\n", "exit": 7, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
            cases.append({"case": "exit7", "command": cmd, "cwd": str(self.project), "timeout": 5000, "expected_markers": ["BEFORE", "ERR7"], "native": result})
            self.record_case(cases[-1])
            self.next_text("exit7")

            cmd = "ulimit -c 0; kill -SEGV $$"
            _, result = self.scenario("crash", cmd, {"stdout": "", "stderr": "", "exit": None, "signal": 11, "timedOut": False, "cancelled": False, "truncated": False})
            cases.append({"case": "crash", "command": cmd, "cwd": str(self.project), "timeout": 5000, "expected_markers": [], "native": result})
            self.record_case(cases[-1])
            self.next_text("crash")

            marker = self.comparison / "timeout-leak"
            marker.unlink(missing_ok=True)
            cmd = f"printf 'READY\\n'; (sleep 2; printf 'LEAK\\n' > {marker}) & wait"
            _, result = self.scenario("timeout", cmd, {"timedOut": True}, timeout=200)
            cases.append({"case": "timeout", "command": cmd, "cwd": str(self.project), "timeout": 200, "marker": str(marker), "expected_markers": ["READY"], "native": result})
            self.record_case(cases[-1])
            time.sleep(3)
            self.assertFalse(marker.exists())
            self.next_text("timeout")

            marker = self.comparison / "timeout-leak"
            marker.unlink(missing_ok=True)
            cmd = f"printf 'READY\\n'; (sleep 2; printf 'LEAK\\n' > {marker}) & wait"
            self.server.command, self.server.cwd, self.server.timeout = cmd, str(self.project), 10000
            self.server.workdir = self.server.cwd
            requests_before_cancel = len(self.server.requests)
            agent.send("session.create", sessionID="cancel")
            agent.send("session.prompt", sessionID="cancel", itemID="cancel-input", text="cancel", resume=False)
            resume_result = []
            resume_worker = threading.Thread(target=lambda: resume_result.append(agent.send("session.resume", sessionID="cancel", timeout=10)))
            resume_worker.start()
            started = agent.until_event(lambda e: e.get("event") == "tool.started" and e.get("sessionID") == "cancel", timeout=10)
            agent.until_event(lambda e: e.get("event") == "tool.output" and e.get("sessionID") == "cancel" and "READY" in e.get("text", ""), timeout=12)
            interrupt_reply = agent.send("session.interrupt", sessionID="cancel", awaitSettlement=True, timeout=8)
            self.assertTrue(interrupt_reply["ok"])
            self.assertTrue(interrupt_reply["result"]["interrupted"])
            resume_worker.join(timeout=2)
            self.assertFalse(resume_worker.is_alive())
            self.assertEqual(resume_result[0].get("ok"), False)
            self.assertEqual(resume_result[0].get("error", {}).get("code"), "INTERRUPTED")
            cancelled = agent.until_event(lambda e: e.get("event") == "tool.completed" and e.get("sessionID") == "cancel", timeout=10)
            result = json.loads(cancelled["content"])
            cases.append({"case": "cancel", "command": cmd, "cwd": str(self.project), "timeout": 10000, "marker": str(marker), "expected_markers": ["READY"], "native": result})
            self.record_case(cases[-1])
            outputs = [e for e in agent.events if e.get("event") == "tool.output" and e.get("sessionID") == "cancel" and e.get("callID") == cancelled.get("callID")]
            self.assertEqual(started.get("callID"), cancelled.get("callID"))
            self.assertIsInstance(started.get("pid"), int)
            self.assertEqual(cancelled.get("name"), "shell")
            self.assertEqual(cancelled.get("itemID"), "cancel-input")
            self.assertEqual("".join(e.get("text", "") for e in outputs if e.get("stream") == "stdout"), result["stdout"])
            self.assertEqual("".join(e.get("text", "") for e in outputs if e.get("stream") == "stderr"), result["stderr"])
            self.assertTrue(all(e.get("itemID") == "cancel-input" and e.get("name") == "shell" for e in outputs))
            history = agent.send("session.history", sessionID="cancel")["result"]["messages"]
            self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == cancelled.get("callID") for message in history))
            self.assertEqual(len(self.server.requests) - requests_before_cancel, 1)
            self.assertTrue(result["cancelled"])
            time.sleep(3)
            self.assertFalse(marker.exists())
            self.next_text("cancel")

            disabled = self.launch_disabled()
            marker = self.comparison / "disabled-marker"
            marker.unlink(missing_ok=True)
            cmd = f"printf BAD > {marker}"
            before_disabled = len(self.server.requests)
            self.server.command, self.server.cwd, self.server.timeout = cmd, str(self.project), 5000
            disabled.send("session.create", sessionID="disabled")
            disabled.send("session.prompt", sessionID="disabled", itemID="disabled-input", text="disabled", resume=False)
            disabled.send("session.resume", sessionID="disabled", timeout=10)
            failed = disabled.until_event(lambda e: e.get("event") == "execution.failed" and e.get("sessionID") == "disabled", timeout=10)
            disabled_requests = self.server.requests[before_disabled:]
            cases.append({"case": "disabled", "command": cmd, "cwd": str(self.project), "timeout": 5000, "marker": str(marker), "expected_markers": [], "expected_stdout": "", "expected_stderr": "", "native": {"executionFailure": failed}})
            self.record_case(cases[-1], disabled)
            self.assertFalse(marker.exists())
            self.assertFalse(any("shell" == tool.get("function", {}).get("name") for req in disabled_requests for tool in req.get("tools", [])))
            self.next_text_with_agent(disabled, "disabled")
            disabled_evidence = {"operations": disabled.operations, "events": disabled.events, "replies": disabled.replies}
            disabled.close()
            self.agent = agent

            payload = {"cases": self.case_records, "synthetic_environment": {"BASH_TEST_VALUE": VALUE}, "native_tool_observations": [e for e in agent.events + disabled.events if e.get("event", "").startswith("tool.")], "native_operations": agent.operations, "disabled_evidence": disabled_evidence, "provider_request_count": len(self.server.requests), "outcome03_public_captures": self.outcome_captures}
            (self.artifacts / "original-comparison-inputs.json").write_text(json.dumps(payload, indent=2) + "\n")
        finally:
            self.agent = agent

    def test_shell_stdout_streams_before_process_exit(self):
        marker = Path(os.environ["ROOT_SHELL_RELEASE_MARKER"])
        self.assertTrue(marker.is_absolute())
        self.assertFalse(marker.exists())
        command = (
            "printf 'FIRST\\n' &&\n"
            f"while [ ! -f {shlex.quote(str(marker))} ]; do sleep 0.02; done &&\n"
            "printf 'LAST\\n'"
        )
        receipt = {
            "marker_path": str(marker),
            "marker_initially_absent": True,
            "event": None,
            "content": None,
            "live_pid_witness": None,
            "observed_monotonic": None,
            "release_monotonic": None,
            "worker_joined": False,
        }

        def setup_agent(agent):
            agent.watch_output = {"sessionID": "stream-release", "text": "FIRST"}

        def resume_while_observing(agent, case):
            worker_outcome = {"reply": None, "exception": None}

            def resume():
                try:
                    worker_outcome["reply"] = agent.send("session.resume", sessionID=case, timeout=10)
                except Exception as error:
                    worker_outcome["exception"] = error

            worker = threading.Thread(target=resume)
            worker.start()
            observation_error = None
            try:
                first = agent.until_event(lambda event: event.get("event") == "tool.output" and event.get("sessionID") == case and event.get("stream") == "stdout" and "FIRST\n" in event.get("text", ""), timeout=12)
                event_index = agent.events.index(first)
                receipt.update({
                    "event": first,
                    "content": first.get("text"),
                    "live_pid_witness": agent.live_progress,
                    "observed_monotonic": agent.event_times[event_index],
                })
                self.record_outcome_capture(case, {"case": case, "early_receipt": receipt})
                self.assertEqual(agent.live_progress["pid"], next(event["pid"] for event in agent.events if event.get("event") == "tool.started" and event.get("sessionID") == case and event.get("callID") == first.get("callID")))
                self.assertTrue(agent.live_progress["alive"])
                self.assertTrue(agent.live_progress["non_zombie"])
                self.assertIsNone(agent.process.poll())
                self.assertFalse(any(event.get("event") == "tool.completed" and event.get("sessionID") == case for event in agent.events))
                self.assertFalse(marker.exists())
                receipt["release_monotonic"] = time.monotonic()
                marker.write_text("release\n")
                self.record_outcome_capture(case, {"case": case, "early_receipt": receipt})
                worker.join(timeout=8)
                receipt["worker_joined"] = not worker.is_alive()
                if worker.is_alive():
                    raise TimeoutError("public resume did not settle after marker release")
            except Exception as error:
                observation_error = error
                receipt["observation_exception"] = {"type": type(error).__name__, "message": str(error)}
            finally:
                if not marker.exists() and agent.process.poll() is None:
                    try:
                        agent.send("session.interrupt", sessionID=case, awaitSettlement=True, timeout=8)
                    except Exception as error:
                        receipt["release_cleanup_error"] = str(error)
                worker.join(timeout=2)
                receipt["worker_joined"] = not worker.is_alive()
                if worker_outcome["exception"] is not None:
                    error = worker_outcome["exception"]
                    receipt["resume_exception"] = {"type": type(error).__name__, "message": str(error), "repr": repr(error)}
                if observation_error is not None and worker_outcome["exception"] is not None:
                    receipt["worker_exception_diagnostic"] = receipt["resume_exception"]
            if observation_error is not None:
                raise observation_error
            if worker_outcome["exception"] is not None:
                raise worker_outcome["exception"]
            if worker_outcome["reply"] is None:
                error = RuntimeError("public resume worker returned no reply")
                receipt["resume_exception"] = {"type": type(error).__name__, "message": str(error), "repr": repr(error)}
                raise error
            return worker_outcome["reply"]

        native = self.run_recorded_success(
            "stream-release",
            command,
            "FIRST\nLAST\n",
            self.project,
            expected_markers=["FIRST", "LAST"],
            setup_agent=setup_agent,
            resume_action=resume_while_observing,
            early_receipt=receipt,
        )
        self.assertLess(receipt["observed_monotonic"], receipt["release_monotonic"])
        last_event = next(event for event in native["outputs"] if event.get("stream") == "stdout" and "LAST\n" in event.get("text", ""))
        self.assertLess(receipt["release_monotonic"], self.agent.event_times[self.agent.events.index(last_event)])
        self.assertLess(self.agent.events.index(last_event), self.agent.events.index(native["completed"]))
        self.assertTrue(receipt["marker_removed"])
        self.assertTrue(receipt["worker_joined"])
        self.assertTrue(receipt["agent_closed"])
        self.assertTrue(receipt["provider_closed"])

    def test_shell_command_environment_overrides_are_scoped(self):
        environment = {"SYNTHETIC_OVERRIDE": "parent-value", "SYNTHETIC_UNSET": "parent-present"}
        work = self.comparison / "env-work"
        work.mkdir(exist_ok=True)
        command = "printf 'parent-override=%s\\nparent-unset=%s\\n' \"$SYNTHETIC_OVERRIDE\" \"$SYNTHETIC_UNSET\"\nenv -u SYNTHETIC_UNSET SYNTHETIC_OVERRIDE=child-value /bin/sh -c 'printf \"child-override=%s\\nchild-unset=%s\\n\" \"$SYNTHETIC_OVERRIDE\" \"${SYNTHETIC_UNSET-absent}\"'\nprintf 'parent-after-override=%s\\nparent-after-unset=%s\\n' \"$SYNTHETIC_OVERRIDE\" \"$SYNTHETIC_UNSET\""
        expected_stdout = "parent-override=parent-value\nparent-unset=parent-present\nchild-override=child-value\nchild-unset=absent\nparent-after-override=parent-value\nparent-after-unset=parent-present\n"
        native = self.run_recorded_success("env-scope", command, expected_stdout, work, environment, ["parent-override=parent-value", "child-override=child-value", "child-unset=absent", "parent-after-unset=parent-present"])
        self.assertEqual(native["result"]["stdout"], expected_stdout)
        self.assertEqual(native["result"]["stderr"], "")
        self.assertTrue(all(marker in expected_stdout for marker in ("parent-override=parent-value", "child-override=child-value", "child-unset=absent", "parent-after-unset=parent-present")))

    def test_shell_stdin(self):
        work = self.comparison / "stdin-work"
        work.mkdir(exist_ok=True)
        command = r"""set -o pipefail
python3 -c 'import sys; data=sys.stdin.buffer.read(); assert data == b"", repr(data); print("EOF")' &&
printf 'line-one\nline-two\n' |
python3 -c 'import sys; data=sys.stdin.buffer.read(); assert data == b"line-one\nline-two\n", repr(data); print("DATA=" + data.hex())'"""
        expected_stdout = "EOF\nDATA=6c696e652d6f6e650a6c696e652d74776f0a\n"
        native = self.run_recorded_success("stdin", command, expected_stdout, work, expected_markers=["EOF", "DATA=6c696e652d6f6e650a6c696e652d74776f0a"])
        self.assertEqual(native["result"], {"stdout": expected_stdout, "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})

    def test_shell_stdout_and_stderr_streams(self):
        work = self.comparison / "streams-work"
        work.mkdir(exist_ok=True)
        command = "printf 'PIPE_OUT\\n' && printf 'PIPE_ERR\\n' >&2"
        native = self.run_recorded_success(
            "streams",
            command,
            "PIPE_OUT\n",
            work,
            expected_markers=["PIPE_OUT", "PIPE_ERR"],
            expected_stderr="PIPE_ERR\n",
        )
        self.assertEqual(native["result"], {"stdout": "PIPE_OUT\n", "stderr": "PIPE_ERR\n", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})

    def launch_disabled(self):
        saved = self.agent
        self.agent = None
        agent = self.launch(policy="none")
        self.agent = saved
        return agent

    def next_text_with_agent(self, agent, case):
        self.server.command = "printf 'NEXT_DONE\\n'"
        agent.send("session.prompt", sessionID=case, itemID=f"{case}-next", text="continue", resume=False)
        agent.send("session.resume", sessionID=case, timeout=10)
        self.assertEqual(agent.process.poll(), None)
        history = agent.send("session.history", sessionID=case)["result"]["messages"]
        input_index = next(index for index, message in enumerate(history) if message.get("role") == "user" and message.get("itemID") == f"{case}-next")
        self.assertTrue(any(message.get("role") == "assistant" and "NEXT_DONE" in message.get("content", "") for message in history[input_index + 1 :]))


if __name__ == "__main__":
    unittest.main()
