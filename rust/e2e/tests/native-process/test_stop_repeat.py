"""Public JSONL coverage for repeated stops and witness isolation."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shlex
import time
import unittest
import uuid
from pathlib import Path


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_stop_repeat_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


class NativeProcessStopRepeatTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_PROCESS_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_PROCESS_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_PROCESS_RUST_BIN"]
        self.bun = os.environ["ROOT_PROCESS_BUN"]
        self.host = os.environ["ROOT_PROCESS_HOST"]
        self.token = uuid.uuid4().hex
        self.database_root = self.artifacts / ("native-stop-repeat-" + self.token)
        self.database_root.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifacts / "stop-repeat-evidence.json"
        self.processes = {"a": {"release": self.artifacts / ("stop-repeat-a-" + self.token), "pid": None, "startTick": None}, "b": {"release": self.artifacts / ("stop-repeat-b-" + self.token), "pid": None, "startTick": None}}
        self.observed = {"fixtureBefore": self._fixture_state(), "case": {"operations": [], "processes": {}, "cleanup": []}}
        self.addCleanup(self._save)
        self._save()
        self.addCleanup(self._cleanup_processes)
        Agent = _load_agent()
        self.agent = Agent(self._argv(), self.artifacts, "stop-repeat-" + self.token)
        self.agent_state = {"receipt": None}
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
            self.binary, "agent", "--db", str(self.database_root / "stop-repeat.db"), "--directory", str(self.root),
            "--base-url", "http://127.0.0.1:9/v1", "--model", "local-process", "--bun", self.bun, "--host", self.host,
            "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", "shell",
            "--max-steps", "4", "--timeout-ms", "5000",
        ]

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

    def _close_agent(self):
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
        self._close_agent()

    def _proc_stat(self, pid):
        try:
            raw = (Path("/proc") / str(pid) / "stat").read_text(encoding="utf-8")
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            return None
        closing = raw.rfind(")")
        tail = raw[closing + 2 :].split()
        return {"pid": int(raw[: raw.find(" ")]), "startTick": int(tail[19])}

    def _same_generation(self, state):
        if state["pid"] is None or state["startTick"] is None:
            return None
        current = self._proc_stat(state["pid"])
        if current is None or current["startTick"] != state["startTick"]:
            return None
        return current

    def _wait_gone(self, state, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._same_generation(state) is None:
                return True
            time.sleep(0.05)
        return self._same_generation(state) is None

    def _cleanup_processes(self):
        failures = []
        outcome = {}
        for label, state in self.processes.items():
            if state["pid"] is not None and self._same_generation(state) is not None and not state["release"].exists():
                try:
                    state["release"].write_text("release\n", encoding="utf-8")
                except BaseException as error:
                    failures.append(f"could not release owned process {label}: {type(error).__name__}")
            gone = self._wait_gone(state)
            outcome[label] = {"pid": state["pid"], "startTick": state["startTick"], "pidGone": gone, "releaseExists": state["release"].exists()}
            if not gone:
                failures.append(f"owned process {label} remained alive during cleanup")
        self.observed["case"]["cleanup"].append({"processes": outcome})
        try:
            self._save()
        except BaseException as error:
            failures.append(f"process cleanup evidence save failed: {type(error).__name__}")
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

    def _command(self, label, release):
        word = "FIRST" if label == "a" else "WITNESS"
        return f"printf '{word}_READY\\n'; while [ ! -f {shlex.quote(str(release))} ]; do sleep 0.02; done; printf '{word}_DONE\\n'"

    def _create(self, label):
        state = self.processes[label]
        command = self._command(label, state["release"])
        reply = self._send("shell.create", {"command": command, "cwd": str(self.root), "timeout": 9000})
        result = reply.get("result") or {}
        state.update({"id": result.get("id"), "pid": result.get("pid"), "command": command})
        witness = self._proc_stat(state["pid"]) if isinstance(state["pid"], int) else None
        state["startTick"] = witness.get("startTick") if witness else None
        self.observed["case"]["processes"][label] = {"create": reply, "witness": witness, "release": str(state["release"])}
        self._save()
        return reply, result

    def _wait_output(self, state, expected, timeout=5):
        deadline = time.monotonic() + timeout
        replies = []
        latest = None
        while time.monotonic() < deadline:
            latest = self._send("shell.output", {"shellID": state["id"]})
            replies.append(latest)
            if expected in (latest.get("result") or {}).get("output", ""):
                return latest, replies
            time.sleep(0.03)
        return latest, replies

    def test_repeat_and_unknown_stop_preserve_witness_process(self):
        self.agent.start()
        case = self.observed["case"]
        create_a, result_a = self._create("a")
        create_b, result_b = self._create("b")
        id_a = result_a.get("id")
        id_b = result_b.get("id")
        state_a = self.processes["a"]
        state_b = self.processes["b"]
        get_a = self._send("shell.get", {"shellID": id_a})
        get_b_before = self._send("shell.get", {"shellID": id_b})
        ready_b, ready_b_polls = self._wait_output(state_b, "WITNESS_READY\n")
        case["beforeStops"] = {"getA": get_a, "getB": get_b_before, "readyB": ready_b, "readyBPolls": ready_b_polls}
        witness_b_before = self._proc_stat(state_b["pid"]) if isinstance(state_b["pid"], int) else None
        case["witnessBBefore"] = witness_b_before
        self._save()

        unused_id = "sh_unused_" + self.token
        stop_a = self._send("shell.stop", {"shellID": id_a})
        stop_a_again = self._send("shell.stop", {"shellID": id_a})
        stop_unused = self._send("shell.stop", {"shellID": unused_id})
        get_a_after = self._send("shell.get", {"shellID": id_a})
        output_a_after = self._send("shell.output", {"shellID": id_a})
        get_unused = self._send("shell.get", {"shellID": unused_id})
        output_unused = self._send("shell.output", {"shellID": unused_id})
        missing_id = self._send("shell.stop")
        non_string_id = self._send("shell.stop", {"shellID": []})
        empty_id = self._send("shell.stop", {"shellID": ""})
        unknown_field = self._send("shell.stop", {"shellID": id_b, "unexpected": True})
        get_b_after = self._send("shell.get", {"shellID": id_b})
        witness_b_after = self._proc_stat(state_b["pid"]) if isinstance(state_b["pid"], int) else None
        case["stopResults"] = {"first": stop_a, "repeat": stop_a_again, "unused": stop_unused}
        case["staleHandles"] = {"getA": get_a_after, "outputA": output_a_after, "getUnused": get_unused, "outputUnused": output_unused}
        case["invalidStops"] = {"missing": missing_id, "nonString": non_string_id, "empty": empty_id, "unknownField": unknown_field}
        case["getBAfter"] = get_b_after
        case["witnessBAfter"] = witness_b_after
        self._save()

        state_b["release"].write_text("release\n", encoding="utf-8")
        b_deadline = time.monotonic() + 8
        b_terminal = None
        b_output = None
        while time.monotonic() < b_deadline:
            b_terminal = self._send("shell.get", {"shellID": id_b}, b_deadline)
            b_output = self._send("shell.output", {"shellID": id_b}, b_deadline)
            result = b_terminal.get("result") or {}
            if result.get("status") == "exited" and "WITNESS_DONE\n" in (b_output.get("result") or {}).get("output", ""):
                break
            time.sleep(0.05)
        a_gone = self._wait_gone(state_a)
        b_gone = self._wait_gone(state_b)
        marker_a_exists = state_a["release"].exists()
        fixture_after = self._fixture_state()
        case["bTerminal"] = b_terminal
        case["bOutput"] = b_output
        case["leadersGone"] = {"a": a_gone, "b": b_gone}
        case["releaseAExists"] = marker_a_exists
        self.observed["fixtureAfter"] = fixture_after
        self._save()
        self._close_agent()

        self.assertTrue(create_a.get("ok"))
        self.assertTrue(create_b.get("ok"))
        self.assertNotEqual(id_a, id_b)
        self.assertNotEqual(state_a["pid"], state_b["pid"])
        for state, result, reply in ((state_a, result_a, get_a), (state_b, result_b, get_b_before)):
            self.assertTrue(str(result.get("id", "")).startswith("sh_"))
            self.assertIsInstance(result.get("pid"), int)
            self.assertGreater(result["pid"], 0)
            self.assertIsInstance(state["startTick"], int)
            self.assertEqual(result.get("command"), state["command"])
            reply_result = reply.get("result") or {}
            self.assertEqual(reply_result.get("status"), "running")
            self.assertEqual(reply_result.get("id"), result.get("id"))
            self.assertEqual(reply_result.get("command"), state["command"])
            self.assertEqual(reply_result.get("pid"), state["pid"])
        self.assertTrue(ready_b.get("ok"))
        self.assertIn("WITNESS_READY\n", (ready_b.get("result") or {}).get("output", ""))
        self.assertIsNotNone(witness_b_before)
        self.assertEqual(witness_b_before.get("pid"), state_b["pid"])
        self.assertEqual(witness_b_before.get("startTick"), state_b["startTick"])
        self.assertIsNotNone(witness_b_after)
        self.assertEqual(witness_b_after.get("pid"), witness_b_before.get("pid"))
        self.assertEqual(witness_b_after.get("startTick"), witness_b_before.get("startTick"))
        self.assertEqual((get_b_after.get("result") or {}).get("status"), "running")
        self.assertEqual((get_b_after.get("result") or {}).get("id"), id_b)
        self.assertEqual((get_b_after.get("result") or {}).get("command"), state_b["command"])
        self.assertEqual((get_b_after.get("result") or {}).get("pid"), state_b["pid"])
        for stop_reply in (stop_a, stop_a_again, stop_unused):
            self.assertTrue(stop_reply.get("ok"))
            self.assertIn("result", stop_reply)
            self.assertIsNone(stop_reply.get("result"))
        for stale in (get_a_after, output_a_after, get_unused, output_unused):
            self.assertEqual(stale.get("error", {}).get("code"), "NOT_FOUND")
        for invalid_stop in (missing_id, non_string_id, empty_id, unknown_field):
            self.assertEqual(invalid_stop.get("error", {}).get("code"), "INVALID_REQUEST")
            self.assertNotIn("result", invalid_stop)
        self.assertEqual((b_terminal.get("result") or {}).get("status"), "exited")
        self.assertEqual((b_terminal.get("result") or {}).get("exit"), 0)
        self.assertIn("WITNESS_DONE\n", (b_output.get("result") or {}).get("output", ""))
        self.assertTrue(a_gone)
        self.assertTrue(b_gone)
        self.assertFalse(marker_a_exists)
        self.assertEqual(fixture_after, self.observed["fixtureBefore"])
        self.assertFalse(self._agent_receipt_failures(self.agent_state["receipt"]))


if __name__ == "__main__":
    unittest.main()
