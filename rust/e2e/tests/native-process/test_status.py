"""Public JSONL coverage for native shell process status."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shlex
import sys
import time
import unittest
import uuid
from pathlib import Path


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_status_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


class NativeProcessStatusTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_PROCESS_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_PROCESS_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_PROCESS_RUST_BIN"]
        self.bun = os.environ["ROOT_PROCESS_BUN"]
        self.host = os.environ["ROOT_PROCESS_HOST"]
        self.token = uuid.uuid4().hex
        self.database_root = self.artifacts / ("native-status-" + self.token)
        self.database_root.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifacts / "status-evidence.json"
        self.observed = {"fixtureBefore": self._fixture_state(), "case": {"operations": [], "polls": [], "cleanup": []}}
        self.addCleanup(self._save)
        self._save()

    def _save(self):
        temporary = self.evidence_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.observed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.evidence_path)

    def _fixture_state(self):
        state = []
        for path in sorted([self.root, *self.root.rglob("*")]):
            relative = "." if path == self.root else path.relative_to(self.root).as_posix()
            if path.is_symlink():
                state.append({"path": relative, "type": "symlink", "target": os.readlink(path)})
            elif path.is_dir():
                state.append({"path": relative, "type": "directory"})
            else:
                content = path.read_bytes()
                state.append({"path": relative, "type": "file", "bytesLength": len(content), "sha256": hashlib.sha256(content).hexdigest(), "mode": oct(path.stat().st_mode & 0o777)})
        return state

    def _argv(self):
        return [
            self.binary, "agent", "--db", str(self.database_root / "status.db"), "--directory", str(self.root),
            "--base-url", "http://127.0.0.1:9/v1", "--model", "local-process", "--bun", self.bun, "--host", self.host,
            "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", "shell",
            "--max-steps", "4", "--timeout-ms", "5000",
        ]

    def _register_agent(self):
        Agent = _load_agent()
        agent = Agent(self._argv(), self.artifacts, "status-" + self.token)
        state = {"receipt": None}
        self.addCleanup(self._cleanup_agent, agent, state)
        return agent, state

    def _cleanup_agent(self, agent, state):
        if state["receipt"] is not None:
            return
        failures = []
        try:
            receipt = agent.close()
        except BaseException as error:
            receipt = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__}")
        state["receipt"] = receipt
        self.observed["case"]["cleanup"].append({"agent": receipt})
        if not receipt.get("reply", {}).get("ok"):
            failures.append("public Agent close failed")
        if receipt.get("exit") != 0:
            failures.append("Agent did not exit naturally")
        if receipt.get("fallback") is not None or receipt.get("errors"):
            failures.append("Agent cleanup reported fallback/errors")
        for field in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed"):
            if not receipt.get(field):
                failures.append(f"Agent cleanup did not confirm {field}")
        try:
            self._save()
        except BaseException as error:
            failures.append(f"Agent cleanup evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _close_agent(self, agent, state):
        self._cleanup_agent(agent, state)

    def _register_child(self, release, completed):
        state = {"pid": None, "cleanup": None}
        child = {"release": release, "completed": completed, "state": state}
        self.addCleanup(self._cleanup_child, child)
        return state

    def _wait_pid_gone(self, pid, timeout):
        process_path = Path("/proc") / str(pid)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not process_path.exists():
                return True
            time.sleep(0.05)
        return not process_path.exists()

    def _cleanup_child(self, child):
        state = child["state"]
        if state["cleanup"] is not None:
            return
        outcome = {"pid": state["pid"], "releasedForCleanup": False, "pidGone": True}
        failures = []
        try:
            if state["pid"] is not None and Path("/proc", str(state["pid"])).exists():
                child["release"].write_text("release\n", encoding="utf-8")
                outcome["releasedForCleanup"] = True
                outcome["pidGone"] = self._wait_pid_gone(state["pid"], 10)
            if not outcome["pidGone"]:
                failures.append("owned shell child remained alive during cleanup")
            state["cleanup"] = outcome
            self.observed["case"]["cleanup"].append({"child": outcome})
        except BaseException as error:
            state["cleanup"] = {**outcome, "error": type(error).__name__}
            self.observed["case"]["cleanup"].append({"child": state["cleanup"]})
            failures.append(f"owned shell child cleanup failed: {type(error).__name__}")
        try:
            self._save()
        except BaseException as error:
            failures.append(f"child cleanup evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _command(self, release, completed):
        code = (
            "import pathlib,time; "
            f"release=pathlib.Path({str(release)!r}); completed=pathlib.Path({str(completed)!r}); "
            "deadline=time.monotonic()+25; "
            "exec('while not release.exists() and time.monotonic()<deadline: time.sleep(0.02)'); "
            "completed.write_text('completed\\n') if release.exists() else None"
        )
        return shlex.quote(sys.executable) + " -c " + shlex.quote(code)

    def _send(self, agent, operation, fields=None, deadline=None):
        request_fields = fields or {}
        try:
            reply = agent.send(operation, _deadline=deadline, **request_fields)
        except BaseException as error:
            reply = {"transportError": type(error).__name__}
            self.observed["case"]["operations"].append({"operation": operation, "fields": request_fields, "reply": reply})
            try:
                self._save()
            except BaseException as capture_error:
                self.observed["case"].setdefault("captureErrors", []).append(type(capture_error).__name__)
            raise
        self.observed["case"]["operations"].append({"operation": operation, "fields": request_fields, "reply": reply})
        self._save()
        return reply

    def test_running_terminal_and_invalid_shell_status(self):
        agent, agent_state = self._register_agent()
        agent.start()
        release = self.artifacts / ("status-release-" + self.token)
        completed = self.artifacts / ("status-completed-" + self.token)
        child_state = self._register_child(release, completed)
        command = self._command(release, completed)
        create = self._send(agent, "shell.create", {"command": command, "cwd": str(self.root)})
        create_result = create.get("result") or {}
        shell_id = create_result.get("id")
        pid = create_result.get("pid")
        child_state["pid"] = pid
        case = self.observed["case"]
        case["create"] = create
        case["release"] = str(release)
        case["completed"] = str(completed)
        case["command"] = command
        case["runningPidWitness"] = {"pid": pid, "exists": isinstance(pid, int) and Path("/proc", str(pid)).exists()}
        self._save()

        running_replies = [self._send(agent, "shell.get", {"shellID": shell_id}) for _ in range(2)]
        running_results = [reply.get("result") or {} for reply in running_replies]
        self.assertTrue(all(reply.get("ok") for reply in running_replies))
        self.assertTrue(case["runningPidWitness"]["exists"])
        self.assertFalse(release.exists())
        self.assertFalse(completed.exists())

        release.write_text("release\n", encoding="utf-8")
        deadline = time.monotonic() + 20
        terminal_reply = None
        terminal_result = {}
        while time.monotonic() < deadline:
            try:
                terminal_reply = self._send(agent, "shell.get", {"shellID": shell_id}, deadline)
            except BaseException as error:
                case["pollError"] = type(error).__name__
                try:
                    self._save()
                except BaseException as capture_error:
                    case.setdefault("captureErrors", []).append(type(capture_error).__name__)
                raise
            terminal_result = terminal_reply.get("result") or {}
            case["polls"].append(terminal_reply)
            self._save()
            if terminal_result.get("status") == "exited":
                break
            time.sleep(0.05)
        repeated_terminal_reply = self._send(agent, "shell.get", {"shellID": shell_id})
        repeated_terminal_result = repeated_terminal_reply.get("result") or {}
        unknown = self._send(agent, "shell.get", {"shellID": "sh_unknown_" + self.token})
        invalid = self._send(agent, "shell.get", {"shellID": 9})
        pid_gone = self._wait_pid_gone(pid, 10) if isinstance(pid, int) and pid > 0 else False

        timeout_release = self.artifacts / ("status-timeout-release-" + self.token)
        timeout_completed = self.artifacts / ("status-timeout-completed-" + self.token)
        timeout_child_state = self._register_child(timeout_release, timeout_completed)
        timeout_command = self._command(timeout_release, timeout_completed)
        timeout_create = self._send(agent, "shell.create", {"command": timeout_command, "cwd": str(self.root), "timeout": 1500})
        timeout_create_result = timeout_create.get("result") or {}
        timeout_id = timeout_create_result.get("id")
        timeout_pid = timeout_create_result.get("pid")
        timeout_child_state["pid"] = timeout_pid
        timeout_case = {
            "create": timeout_create,
            "command": timeout_command,
            "release": str(timeout_release),
            "completed": str(timeout_completed),
            "pidWitness": {"pid": timeout_pid, "exists": isinstance(timeout_pid, int) and Path("/proc", str(timeout_pid)).exists()},
            "polls": [],
        }
        case["timeoutCase"] = timeout_case
        self._save()
        timeout_deadline = time.monotonic() + 15
        timeout_terminal_reply = None
        timeout_terminal_result = {}
        while time.monotonic() < timeout_deadline:
            try:
                timeout_terminal_reply = self._send(agent, "shell.get", {"shellID": timeout_id}, timeout_deadline)
            except BaseException as error:
                timeout_case["pollError"] = type(error).__name__
                try:
                    self._save()
                except BaseException as capture_error:
                    timeout_case.setdefault("captureErrors", []).append(type(capture_error).__name__)
                raise
            timeout_terminal_result = timeout_terminal_reply.get("result") or {}
            timeout_case["polls"].append(timeout_terminal_reply)
            self._save()
            if timeout_terminal_result.get("status") == "timeout":
                break
            time.sleep(0.05)
        timeout_repeated_reply = self._send(agent, "shell.get", {"shellID": timeout_id})
        timeout_repeated_result = timeout_repeated_reply.get("result") or {}
        timeout_pid_gone = self._wait_pid_gone(timeout_pid, 10) if isinstance(timeout_pid, int) and timeout_pid > 0 else False
        timeout_case.update({"terminal": timeout_terminal_reply, "repeatedTerminal": timeout_repeated_reply, "pidGone": timeout_pid_gone})
        self._save()

        fixture_after = self._fixture_state()
        case["repeatedTerminal"] = repeated_terminal_reply
        case["unknown"] = unknown
        case["invalid"] = invalid
        case["pidGone"] = pid_gone
        case["completedContent"] = completed.read_text(encoding="utf-8") if completed.exists() else None
        self.observed["fixtureAfter"] = fixture_after
        self._save()
        self._close_agent(agent, agent_state)

        self.assertTrue(create.get("ok"))
        self.assertIsInstance(shell_id, str)
        self.assertTrue(shell_id.startswith("sh_"))
        self.assertIsInstance(pid, int)
        self.assertGreater(pid, 0)
        self.assertNotEqual(pid, os.getpid())
        self.assertEqual(create_result.get("command"), command)
        self.assertEqual(create_result.get("cwd"), str(self.root))
        self.assertEqual(create_result.get("metadata"), {})
        self.assertEqual(create_result.get("status"), "running")
        started = create_result.get("time", {}).get("started")
        self.assertIsInstance(started, int)
        self.assertNotIsInstance(started, bool)
        self.assertGreater(started, 0)
        self.assertNotIn("exit", create_result)
        self.assertNotIn("signal", create_result)
        self.assertNotIn("completed", create_result.get("time", {}))
        self.assertTrue(all(reply.get("ok") for reply in running_replies))
        stable_fields = ("id", "command", "cwd", "pid", "metadata")
        for result in running_results:
            self.assertEqual(result.get("status"), "running")
            for field in stable_fields:
                self.assertEqual(result.get(field), create_result.get(field))
            self.assertEqual(result.get("time", {}).get("started"), started)
            self.assertNotIn("exit", result)
            self.assertNotIn("signal", result)
            self.assertNotIn("completed", result.get("time", {}))
        for reply in case["polls"]:
            result = reply.get("result") or {}
            if result.get("status") == "running":
                self.assertNotIn("exit", result)
                self.assertNotIn("signal", result)
                self.assertNotIn("completed", result.get("time", {}))
        self.assertIsNotNone(terminal_reply)
        self.assertTrue(terminal_reply.get("ok"))
        self.assertEqual(terminal_result.get("status"), "exited")
        for field in ("id", "command", "cwd", "pid", "metadata"):
            self.assertEqual(terminal_result.get(field), create_result.get(field))
        self.assertIsInstance(terminal_result.get("exit"), (int, float))
        self.assertNotIsInstance(terminal_result.get("exit"), bool)
        self.assertEqual(terminal_result.get("exit"), 0)
        self.assertNotIn("signal", terminal_result)
        self.assertEqual(terminal_result.get("time", {}).get("started"), started)
        completed_at = terminal_result.get("time", {}).get("completed")
        self.assertIsInstance(completed_at, int)
        self.assertNotIsInstance(completed_at, bool)
        self.assertGreaterEqual(completed_at, started)
        self.assertEqual(repeated_terminal_result.get("status"), "exited")
        for field in (*stable_fields, "exit", "signal"):
            self.assertEqual(repeated_terminal_result.get(field), terminal_result.get(field))
        self.assertEqual(repeated_terminal_result.get("time"), terminal_result.get("time"))
        self.assertEqual(unknown.get("error", {}).get("code"), "NOT_FOUND")
        self.assertEqual(invalid.get("error", {}).get("code"), "INVALID_REQUEST")
        self.assertNotIn("result", invalid)
        self.assertTrue(pid_gone)
        self.assertEqual(case["completedContent"], "completed\n")
        self.assertTrue(timeout_create.get("ok"))
        self.assertEqual(timeout_create_result.get("status"), "running")
        self.assertNotIn("exit", timeout_create_result)
        self.assertNotIn("signal", timeout_create_result)
        self.assertNotIn("completed", timeout_create_result.get("time", {}))
        self.assertIsNotNone(timeout_terminal_reply)
        self.assertTrue(timeout_case["pidWitness"]["exists"])
        self.assertTrue(timeout_terminal_reply.get("ok"))
        self.assertEqual(timeout_terminal_result.get("status"), "timeout")
        self.assertEqual(timeout_terminal_result.get("signal"), "SIGTERM")
        self.assertNotIn("exit", timeout_terminal_result)
        for field in ("id", "command", "cwd", "pid", "metadata"):
            self.assertEqual(timeout_terminal_result.get(field), timeout_create_result.get(field))
        self.assertEqual(timeout_terminal_result.get("id"), timeout_id)
        self.assertEqual(timeout_terminal_result.get("command"), timeout_command)
        self.assertEqual(timeout_terminal_result.get("cwd"), str(self.root))
        self.assertEqual(timeout_terminal_result.get("pid"), timeout_pid)
        timeout_started = timeout_create_result.get("time", {}).get("started")
        self.assertIsInstance(timeout_started, int)
        self.assertNotIsInstance(timeout_started, bool)
        self.assertGreater(timeout_started, 0)
        self.assertEqual(timeout_terminal_result.get("time", {}).get("started"), timeout_started)
        timeout_completed_at = timeout_terminal_result.get("time", {}).get("completed")
        self.assertIsInstance(timeout_completed_at, int)
        self.assertNotIsInstance(timeout_completed_at, bool)
        self.assertGreaterEqual(timeout_completed_at, timeout_started)
        self.assertEqual(timeout_repeated_result.get("status"), "timeout")
        self.assertEqual(timeout_repeated_result.get("signal"), "SIGTERM")
        for field in ("id", "command", "cwd", "pid", "metadata", "signal"):
            self.assertEqual(timeout_repeated_result.get(field), timeout_terminal_result.get(field))
        self.assertEqual(timeout_repeated_result.get("time"), timeout_terminal_result.get("time"))
        for reply in timeout_case["polls"]:
            result = reply.get("result") or {}
            if result.get("status") == "running":
                self.assertNotIn("exit", result)
                self.assertNotIn("signal", result)
                self.assertNotIn("completed", result.get("time", {}))
        self.assertTrue(timeout_pid_gone)
        self.assertEqual(fixture_after, self.observed["fixtureBefore"])
        self.assertFalse(self._agent_receipt_failures(agent_state["receipt"]))

    def _agent_receipt_failures(self, receipt):
        failures = []
        if not receipt.get("reply", {}).get("ok"):
            failures.append("public Agent close failed")
        if receipt.get("exit") != 0:
            failures.append("Agent did not exit naturally")
        if receipt.get("fallback") is not None or receipt.get("errors"):
            failures.append("Agent cleanup reported fallback/errors")
        for field in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed"):
            if not receipt.get(field):
                failures.append(f"Agent cleanup did not confirm {field}")
        return failures


if __name__ == "__main__":
    unittest.main()
