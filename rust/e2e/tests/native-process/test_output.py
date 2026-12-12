"""Public JSONL coverage for native shell output windows."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import time
import unittest
import uuid
from pathlib import Path


WINDOW_INPUTS = {
    "default": {},
    "stdout": {"cursor": 0, "limit": 2},
    "stderr": {"cursor": 2, "limit": 2},
    "whole-character": {"cursor": 4, "limit": 1},
    "inside-character": {"cursor": 5, "limit": 2},
    "zero-limit": {"cursor": 4, "limit": 0},
    "eof": {"cursor": 8, "limit": 1},
    "past-eof": {"cursor": 99, "limit": 1},
}


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_output_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


class NativeProcessOutputTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_PROCESS_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_PROCESS_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_PROCESS_RUST_BIN"]
        self.bun = os.environ["ROOT_PROCESS_BUN"]
        self.host = os.environ["ROOT_PROCESS_HOST"]
        self.expected_path = Path(os.environ["ROOT_PROCESS_OUTPUT_EXPECTED"]).resolve()
        self.expected = json.loads(self.expected_path.read_text(encoding="utf-8"))
        self.token = uuid.uuid4().hex
        self.database_root = self.artifacts / ("native-output-" + self.token)
        self.database_root.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifacts / "output-evidence.json"
        self.observed = {"expectedPath": str(self.expected_path), "fixtureBefore": self._fixture_state(), "case": {"operations": [], "windows": {}, "cleanup": []}}
        self.addCleanup(self._save)
        self._save()
        self.agent_state = {"receipt": None}
        self.child_state = {"pid": None, "cleanup": None}
        self.addCleanup(self._cleanup_child)
        Agent = _load_agent()
        self.agent = Agent(self._argv(), self.artifacts, "output-" + self.token)
        self.addCleanup(self._cleanup_agent)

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
            self.binary, "agent", "--db", str(self.database_root / "output.db"), "--directory", str(self.root),
            "--base-url", "http://127.0.0.1:9/v1", "--model", "local-process", "--bun", self.bun, "--host", self.host,
            "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", "shell",
            "--max-steps", "4", "--timeout-ms", "5000",
        ]

    def _close_agent(self):
        self._perform_agent_close()

    def _perform_agent_close(self):
        if self.agent_state["receipt"] is not None:
            return
        failures = []
        try:
            receipt = self.agent.close()
        except BaseException as error:
            receipt = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__}")
        self.agent_state["receipt"] = receipt
        self.observed["case"]["cleanup"].append({"agent": receipt})
        failures.extend(self._agent_receipt_failures(receipt))
        try:
            self._save()
        except BaseException as error:
            failures.append(f"Agent cleanup evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _cleanup_agent(self):
        self._perform_agent_close()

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

    def _wait_pid_gone(self, pid, timeout=10):
        process_path = Path("/proc") / str(pid)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not process_path.exists():
                return True
            time.sleep(0.05)
        return not process_path.exists()

    def _cleanup_child(self):
        if self.child_state["cleanup"] is not None:
            return
        pid = self.child_state["pid"]
        failures = []
        outcome = {"pid": pid, "pidGone": pid is None or not Path("/proc", str(pid)).exists()}
        try:
            if pid is not None:
                outcome["pidGone"] = self._wait_pid_gone(pid, 10)
            if not outcome["pidGone"]:
                failures.append("owned shell process remained alive during cleanup")
            self.child_state["cleanup"] = outcome
            self.observed["case"]["cleanup"].append({"child": outcome})
        except BaseException as error:
            self.child_state["cleanup"] = {**outcome, "error": type(error).__name__}
            self.observed["case"]["cleanup"].append({"child": self.child_state["cleanup"]})
            failures.append(f"owned shell process cleanup failed: {type(error).__name__}")
        try:
            self._save()
        except BaseException as error:
            failures.append(f"child cleanup evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _send(self, operation, fields=None, deadline=None):
        request_fields = fields or {}
        try:
            reply = self.agent.send(operation, _deadline=deadline, **request_fields)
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

    def test_completed_shell_output_windows(self):
        self.agent.start()
        case = self.observed["case"]
        command = self.expected["command"]
        created = self._send("shell.create", {"command": command, "cwd": str(self.root)})
        create_result = created.get("result") or {}
        shell_id = create_result.get("id")
        pid = create_result.get("pid")
        self.child_state["pid"] = pid
        case["create"] = created
        case["command"] = command
        self._save()

        deadline = time.monotonic() + 20
        terminal_reply = None
        while time.monotonic() < deadline:
            try:
                terminal_reply = self._send("shell.get", {"shellID": shell_id}, deadline)
            except BaseException as error:
                case["pollError"] = type(error).__name__
                try:
                    self._save()
                except BaseException as capture_error:
                    case.setdefault("captureErrors", []).append(type(capture_error).__name__)
                raise
            case.setdefault("polls", []).append(terminal_reply)
            result = terminal_reply.get("result") or {}
            if result.get("status") == "exited":
                break
            time.sleep(0.05)
        if terminal_reply is None or (terminal_reply.get("result") or {}).get("status") != "exited":
            case["terminalNotObserved"] = True
            self._save()
            self.fail("owned shell process did not reach natural exited status before deadline")
        terminal_before = terminal_reply.get("result")
        case["terminalBeforeOutput"] = terminal_before
        self._save()

        windows = {}
        for label, inputs in WINDOW_INPUTS.items():
            request = {"shellID": shell_id, **inputs}
            windows[label] = self._send("shell.output", request)
        ends_before_symbol = self._send("shell.output", {"shellID": shell_id, "cursor": 2, "limit": 3})
        repeated_whole = self._send("shell.output", {"shellID": shell_id, **WINDOW_INPUTS["whole-character"]})
        invalid = {
            "negativeCursor": self._send("shell.output", {"shellID": shell_id, "cursor": -1}),
            "negativeLimit": self._send("shell.output", {"shellID": shell_id, "limit": -1}),
            "wrongCursorType": self._send("shell.output", {"shellID": shell_id, "cursor": "0"}),
            "wrongLimitType": self._send("shell.output", {"shellID": shell_id, "limit": "1"}),
            "unknownShell": self._send("shell.output", {"shellID": "sh_unknown_" + self.token}),
        }
        terminal_after_reply = self._send("shell.get", {"shellID": shell_id})
        terminal_after = terminal_after_reply.get("result") if terminal_after_reply.get("ok") else None
        pid_gone = self._wait_pid_gone(pid) if isinstance(pid, int) and pid > 0 else False
        fixture_after = self._fixture_state()
        case["windows"] = windows
        case["endsBeforeSymbol"] = ends_before_symbol
        case["repeatedWholeCharacter"] = repeated_whole
        case["invalid"] = invalid
        case["terminalAfterOutput"] = terminal_after_reply
        case["pidGone"] = pid_gone
        self.observed["fixtureAfter"] = fixture_after
        self._save()
        self._close_agent()

        self.assertTrue(created.get("ok"))
        self.assertIsInstance(shell_id, str)
        self.assertTrue(shell_id.startswith("sh_"))
        self.assertIsInstance(pid, int)
        self.assertGreater(pid, 0)
        self.assertNotEqual(pid, os.getpid())
        self.assertEqual(create_result.get("command"), command)
        self.assertEqual(terminal_before.get("status"), "exited")
        self.assertEqual(terminal_before.get("exit"), 0)
        self.assertEqual(set(windows), set(self.expected["windows"]))
        for label, expected in self.expected["windows"].items():
            self.assertEqual(windows[label].get("result"), expected)
            self.assertEqual(expected.get("size"), 8)
            self.assertFalse(expected.get("truncated"))
        self.assertEqual(ends_before_symbol.get("result"), self.expected["windows"]["stderr"])
        self.assertEqual(repeated_whole.get("result"), self.expected["windows"]["whole-character"])
        for name in ("negativeCursor", "negativeLimit", "wrongCursorType", "wrongLimitType"):
            self.assertEqual(invalid[name].get("error", {}).get("code"), "INVALID_REQUEST")
            self.assertNotIn("result", invalid[name])
        self.assertEqual(invalid["unknownShell"].get("error", {}).get("code"), "NOT_FOUND")
        self.assertTrue(terminal_after_reply.get("ok"))
        self.assertEqual(terminal_after, terminal_before)
        self.assertTrue(pid_gone)
        self.assertEqual(fixture_after, self.observed["fixtureBefore"])
        self.assertFalse(self._agent_receipt_failures(self.agent_state["receipt"]))


if __name__ == "__main__":
    unittest.main()
