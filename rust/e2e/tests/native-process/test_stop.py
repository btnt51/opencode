"""Public JSONL coverage for stopping owned shell process groups."""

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
    spec = importlib.util.spec_from_file_location("approved_native_stop_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


class NativeProcessStopTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_PROCESS_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_PROCESS_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_PROCESS_RUST_BIN"]
        self.bun = os.environ["ROOT_PROCESS_BUN"]
        self.host = os.environ["ROOT_PROCESS_HOST"]
        self.token = uuid.uuid4().hex
        self.database_root = self.artifacts / ("native-stop-" + self.token)
        self.database_root.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifacts / "stop-evidence.json"
        self.process_state = {"leader": None, "descendants": [], "cleanup": None}
        self.observed = {"fixtureBefore": self._fixture_state(), "case": {"operations": [], "witnesses": {}, "cleanup": []}}
        self.addCleanup(self._save)
        self._save()
        self.addCleanup(self._cleanup_processes)
        Agent = _load_agent()
        self.agent = Agent(self._argv(), self.artifacts, "stop-" + self.token)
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
            self.binary, "agent", "--db", str(self.database_root / "stop.db"), "--directory", str(self.root),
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
        return {
            "pid": int(raw[: raw.find(" ")]),
            "state": tail[0],
            "parentPid": int(tail[1]),
            "processGroup": int(tail[2]),
            "startTick": int(tail[19]),
        }

    def _children(self, pid):
        try:
            raw = (Path("/proc") / str(pid) / "task" / str(pid) / "children").read_text(encoding="ascii")
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            return []
        return [int(value) for value in raw.split()]

    def _group_descendants(self, leader_pid, process_group):
        descendants = {}
        pending = [leader_pid]
        visited = set()
        while pending:
            parent = pending.pop()
            if parent in visited:
                continue
            visited.add(parent)
            children = self._children(parent)
            pending.extend(children)
            for child_pid in children:
                witness = self._proc_stat(child_pid)
                if witness is not None and witness["processGroup"] == process_group:
                    descendants[child_pid] = witness
        return list(descendants.values())

    def _same_generation(self, witness):
        current = self._proc_stat(witness["pid"])
        if current is None or current["startTick"] != witness["startTick"]:
            return None
        return current

    def _processes_stopped(self):
        leader = self.process_state["leader"]
        if leader is None:
            return {"leaderReaped": True, "descendants": []}
        leader_current = self._same_generation(leader)
        descendant_states = [self._same_generation(item) for item in self.process_state["descendants"]]
        return {
            "leaderReaped": leader_current is None,
            "leaderCurrent": leader_current,
            "descendants": [
                {"identity": item, "current": current, "stopped": current is None or current["state"] in ("Z", "X")}
                for item, current in zip(self.process_state["descendants"], descendant_states)
            ],
        }

    def _wait_processes_stopped(self, timeout=10):
        deadline = time.monotonic() + timeout
        latest = self._processes_stopped()
        while time.monotonic() < deadline:
            if latest["leaderReaped"] and all(item["stopped"] for item in latest["descendants"]):
                return latest
            time.sleep(0.05)
            latest = self._processes_stopped()
        return latest

    def _cleanup_processes(self):
        if self.process_state["cleanup"] is not None:
            return
        outcome = self._wait_processes_stopped()
        self.process_state["cleanup"] = outcome
        self.observed["case"]["cleanup"].append({"processes": outcome})
        failures = []
        if not outcome["leaderReaped"]:
            failures.append("owned shell leader was not reaped during cleanup")
        if not all(item["stopped"] for item in outcome["descendants"]):
            failures.append("owned same-group descendant remained running during cleanup")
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

    def _command(self, marker):
        return f"printf 'READY\\n'; (sleep 2; printf 'LEAK\\n' > {shlex.quote(str(marker))}) & wait"

    def test_stop_owned_group_prevents_background_marker(self):
        self.agent.start()
        marker = self.artifacts / ("stop-leak-" + self.token)
        command = self._command(marker)
        case = self.observed["case"]
        case.update({"command": command, "marker": str(marker)})
        self._save()
        request_started = time.monotonic()
        created = self._send("shell.create", {"command": command, "cwd": str(self.root), "timeout": 10000})
        create_result = created.get("result") or {}
        shell_id = create_result.get("id")
        leader_pid = create_result.get("pid")
        leader = self._proc_stat(leader_pid) if isinstance(leader_pid, int) and leader_pid > 0 else None
        self.process_state["leader"] = leader
        case["create"] = created
        case["leaderWitness"] = leader
        self._save()

        output_deadline = time.monotonic() + 1
        ready_output = None
        while time.monotonic() < output_deadline:
            ready_output = self._send("shell.output", {"shellID": shell_id})
            result = ready_output.get("result") or {}
            if "READY\n" in result.get("output", ""):
                break
            time.sleep(0.03)
        running = self._send("shell.get", {"shellID": shell_id})
        descendants_deadline = time.monotonic() + 0.8
        descendants = self._group_descendants(leader_pid, leader["processGroup"]) if leader is not None else []
        while not descendants and time.monotonic() < descendants_deadline:
            time.sleep(0.03)
            descendants = self._group_descendants(leader_pid, leader["processGroup"]) if leader is not None else []
        self.process_state["descendants"] = descendants
        case["running"] = running
        case["readyOutput"] = ready_output
        case["descendantWitnesses"] = descendants
        marker_exists_before_stop = marker.exists()
        case["markerExistsBeforeStop"] = marker_exists_before_stop
        self._save()

        stopped = self._send("shell.stop", {"shellID": shell_id})
        process_outcome = self._wait_processes_stopped()
        old_get = self._send("shell.get", {"shellID": shell_id})
        old_output = self._send("shell.output", {"shellID": shell_id})
        remaining = max(0, request_started + 3 - time.monotonic())
        if remaining:
            time.sleep(remaining)
        marker_exists = marker.exists()
        fixture_after = self._fixture_state()
        case.update({"stop": stopped, "processesAfterStop": process_outcome, "oldGet": old_get, "oldOutput": old_output, "markerExistsAfterThreeSeconds": marker_exists})
        self.observed["fixtureAfter"] = fixture_after
        self._save()
        self._close_agent()

        self.assertTrue(created.get("ok"))
        self.assertIsInstance(shell_id, str)
        self.assertTrue(shell_id.startswith("sh_"))
        self.assertIsInstance(leader_pid, int)
        self.assertGreater(leader_pid, 0)
        self.assertIsNotNone(leader)
        self.assertTrue(ready_output.get("ok"))
        self.assertIn("READY\n", (ready_output.get("result") or {}).get("output", ""))
        self.assertTrue(running.get("ok"))
        self.assertEqual((running.get("result") or {}).get("status"), "running")
        self.assertTrue(descendants)
        self.assertTrue(all(item["processGroup"] == leader["processGroup"] for item in descendants))
        self.assertFalse(marker_exists_before_stop)
        self.assertTrue(stopped.get("ok"))
        self.assertIn("result", stopped)
        self.assertIsNone(stopped.get("result"))
        self.assertTrue(process_outcome["leaderReaped"])
        self.assertTrue(all(item["stopped"] for item in process_outcome["descendants"]))
        self.assertEqual(old_get.get("error", {}).get("code"), "NOT_FOUND")
        self.assertEqual(old_output.get("error", {}).get("code"), "NOT_FOUND")
        self.assertFalse(marker_exists)
        self.assertGreaterEqual(time.monotonic() - request_started, 3)
        self.assertEqual(fixture_after, self.observed["fixtureBefore"])
        self.assertFalse(self._agent_receipt_failures(self.agent_state["receipt"]))


if __name__ == "__main__":
    unittest.main()
