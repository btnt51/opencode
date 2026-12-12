"""Public JSONL coverage for native shell process handles."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shlex
import subprocess
import sys
import time
import unittest
import uuid
from pathlib import Path


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_process_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


class NativeProcessSpawnTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_PROCESS_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_PROCESS_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_PROCESS_RUST_BIN"]
        self.bun = os.environ["ROOT_PROCESS_BUN"]
        self.host = os.environ["ROOT_PROCESS_HOST"]
        self.token = uuid.uuid4().hex
        self.database_root = self.artifacts / ("native-process-" + self.token)
        self.database_root.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifacts / "spawn-evidence.json"
        self.observed = {"fixtureBefore": self._fixture_state(), "cases": [], "cleanup": []}
        self.addCleanup(self._save)
        self._save()
        self.agents = []
        self.children = []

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

    def _argv(self, policy, name):
        return [
            self.binary, "agent", "--db", str(self.database_root / f"{name}.db"), "--directory", str(self.root),
            "--base-url", "http://127.0.0.1:9/v1", "--model", "local-process", "--bun", self.bun, "--host", self.host,
            "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", policy,
            "--max-steps", "4", "--timeout-ms", "5000",
        ]

    def _register_agent(self, policy, name):
        Agent = _load_agent()
        agent = Agent(self._argv(policy, name), self.artifacts, name)
        state = {"receipt": None}
        self.agents.append((agent, name, state))
        self.addCleanup(self._cleanup_agent, agent, name, state)
        return agent, state

    def _cleanup_agent(self, agent, name, state):
        if state["receipt"] is not None:
            return
        failures = []
        try:
            receipt = agent.close()
        except BaseException as error:
            receipt = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__} for {name}")
        state["receipt"] = receipt
        self.observed["cleanup"].append({"agent": name, "receipt": receipt})
        self._save_or_record(failures, f"saving Agent cleanup for {name}")
        failures.extend(self._agent_receipt_failures(receipt, name))
        if failures:
            self.fail("; ".join(failures))

    def _agent_receipt_failures(self, receipt, name):
        failures = []
        if not receipt.get("reply", {}).get("ok"):
            failures.append(f"public close failed for {name}")
        if receipt.get("exit") != 0:
            failures.append(f"Agent did not exit naturally for {name}")
        if receipt.get("fallback") is not None or receipt.get("errors"):
            failures.append(f"Agent cleanup reported fallback/errors for {name}")
        for field in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed"):
            if not receipt.get(field):
                failures.append(f"Agent cleanup did not confirm {field} for {name}")
        return failures

    def _close_agent(self, agent, name, state):
        self._cleanup_agent(agent, name, state)

    def _register_child(self, label, release, completed):
        state = {"pid": None, "released": False, "cleanup": None}
        child = {"label": label, "release": release, "completed": completed, "state": state}
        self.children.append(child)
        self.addCleanup(self._cleanup_child, child)
        return state

    def _cleanup_child(self, child):
        state = child["state"]
        if state["cleanup"] is not None:
            return
        outcome = {"label": child["label"], "pid": state["pid"], "releasedForCleanup": False, "pidGone": True}
        failures = []
        try:
            if state["pid"] is not None and Path("/proc", str(state["pid"])).exists():
                child["release"].write_text("release\n", encoding="utf-8")
                outcome["releasedForCleanup"] = True
                state["released"] = True
                outcome["pidGone"] = self._wait_pid_gone(state["pid"], 10)
            if not outcome["pidGone"]:
                failures.append(f"owned child remained alive during cleanup for {child['label']}")
            state["cleanup"] = outcome
            self.observed["cleanup"].append({"child": outcome})
        except BaseException as error:
            state["cleanup"] = {**outcome, "error": type(error).__name__}
            self.observed["cleanup"].append({"child": state["cleanup"]})
            failures.append(f"owned child cleanup failed for {child['label']}: {type(error).__name__}")
        self._save_or_record(failures, f"saving child cleanup for {child['label']}")
        if failures:
            self.fail("; ".join(failures))

    def _save_or_record(self, failures, context):
        try:
            self._save()
        except BaseException as error:
            failures.append(f"{context}: {type(error).__name__}")

    def _wait_pid_gone(self, pid, timeout=10):
        deadline = time.monotonic() + timeout
        process_path = Path("/proc") / str(pid)
        while time.monotonic() < deadline:
            if not process_path.exists():
                return True
            time.sleep(0.05)
        return not process_path.exists()

    def _proc_witness(self, pid):
        process_path = Path("/proc") / str(pid)
        return {
            "pid": pid,
            "exists": process_path.exists(),
            "cmdlineHex": (process_path / "cmdline").read_bytes().hex() if process_path.exists() else None,
            "cwd": os.readlink(process_path / "cwd") if process_path.exists() else None,
        }

    def _gated_command(self, release, completed):
        code = (
            "import pathlib,time; "
            f"release=pathlib.Path({str(release)!r}); completed=pathlib.Path({str(completed)!r}); "
            "deadline=time.monotonic()+25; "
            "while_wait=0; "
            "exec('while not release.exists() and time.monotonic()<deadline: time.sleep(0.02)'); "
            "completed.write_text('completed\\n') if release.exists() else None"
        )
        return shlex.quote(sys.executable) + " -c " + shlex.quote(code)

    def _create(self, agent, command, **fields):
        return agent.send("shell.create", command=command, **fields)

    def _get(self, agent, shell_id):
        return agent.send("shell.get", shellID=shell_id)

    def _capture(self, case, label, value):
        case.setdefault("operations", []).append({"operation": label, "reply": value})
        self._save()

    def test_shell_create_get_release_policy_and_close(self):
        fixture_before = self._fixture_state()
        self.observed["fixtureBefore"] = fixture_before
        case = {"id": "SPAWN01-02", "operations": [], "artifacts": {}, "cleanup": []}
        self.observed["cases"].append(case)
        self._save()
        agent, agent_state = self._register_agent("shell", "spawn-main-" + self.token)
        agent.start()
        release = self.artifacts / ("release-main-" + self.token)
        completed = self.artifacts / ("completed-main-" + self.token)
        child_state = self._register_child("main", release, completed)
        command = self._gated_command(release, completed)
        created = self._create(agent, command, cwd=str(self.root))
        self._capture(case, "shell.create", created)
        created_result = created.get("result") or {}
        shell_id = created_result.get("id")
        pid = created_result.get("pid")
        child_state["pid"] = pid
        witness = self._proc_witness(pid) if isinstance(pid, int) and pid > 0 else {"pid": pid, "exists": False}
        case["pidWitness"] = witness
        case["artifacts"].update({"release": str(release), "completed": str(completed), "command": command})
        self._save()
        self.assertTrue(created.get("ok"))
        self.assertIsInstance(shell_id, str)
        self.assertTrue(shell_id.startswith("sh_"))
        self.assertIsInstance(pid, int)
        self.assertGreater(pid, 0)
        self.assertNotEqual(pid, os.getpid())
        self.assertEqual(created_result.get("command"), command)
        self.assertEqual(created_result.get("cwd"), str(self.root))
        self.assertEqual(created_result.get("metadata"), {})
        started = created_result.get("time", {}).get("started")
        self.assertIsInstance(started, int)
        self.assertGreater(started, 0)
        self.assertLess(abs(int(time.time() * 1000) - started), 60_000)
        self.assertTrue(witness["exists"])

        self.assertFalse(release.exists())
        self.assertFalse(completed.exists())
        first_get = self._get(agent, shell_id)
        repeated_get = self._get(agent, shell_id)
        self._capture(case, "shell.get while gated", first_get)
        self._capture(case, "shell.get repeated while gated", repeated_get)
        first_get_result = first_get.get("result") or {}
        repeated_get_result = repeated_get.get("result") or {}
        self.assertTrue(first_get.get("ok"))
        self.assertTrue(repeated_get.get("ok"))
        for result in (first_get_result, repeated_get_result):
            self.assertEqual(result.get("id"), shell_id)
            self.assertEqual(result.get("command"), command)
        release.write_text("release\n", encoding="utf-8")
        child_state["released"] = True
        gone = self._wait_pid_gone(pid)
        after_exit_get = self._get(agent, shell_id)
        unknown_get = self._get(agent, "sh_unknown_" + self.token)
        case["artifacts"].update({"released": release.exists(), "completedContent": completed.read_text(encoding="utf-8") if completed.exists() else None, "pidGone": gone})
        self._capture(case, "shell.get after natural exit", after_exit_get)
        self._capture(case, "shell.get unknown id", unknown_get)
        self.assertTrue(gone)
        self.assertTrue(completed.exists())
        self.assertTrue(after_exit_get.get("ok"))
        after_exit_result = after_exit_get.get("result") or {}
        self.assertEqual(after_exit_result.get("id"), shell_id)
        self.assertEqual(after_exit_result.get("command"), command)
        self.assertEqual(unknown_get.get("error", {}).get("code"), "NOT_FOUND")

        invalid_create = self._create(agent, 42)
        self._capture(case, "shell.create invalid command", invalid_create)
        self.assertEqual(invalid_create.get("error", {}).get("code"), "INVALID_REQUEST")
        self.assertNotIn("result", invalid_create)
        self._close_agent(agent, "spawn-main-" + self.token, agent_state)

        denied_case = {"id": "SPAWN01-disabled-policy", "operations": [], "artifacts": {}}
        self.observed["cases"].append(denied_case)
        denied_agent, denied_state = self._register_agent("none", "spawn-denied-" + self.token)
        denied_agent.start()
        denied_marker = self.artifacts / ("disabled-effect-" + self.token)
        denied_command = shlex.quote(sys.executable) + " -c " + shlex.quote(f"from pathlib import Path; Path({str(denied_marker)!r}).write_text('effect\\n')")
        denied = self._create(denied_agent, denied_command, cwd=str(self.root))
        self._capture(denied_case, "shell.create disabled policy", denied)
        time.sleep(0.1)
        denied_case["artifacts"].update({"effectMarker": str(denied_marker), "effectExists": denied_marker.exists()})
        self._save()
        self.assertEqual(denied.get("error", {}).get("code"), "INVALID_REQUEST")
        self.assertNotIn("result", denied)
        self.assertFalse(denied_marker.exists())
        self._close_agent(denied_agent, "spawn-denied-" + self.token, denied_state)

        close_case = {"id": "SPAWN03-close-with-child", "operations": [], "artifacts": {}}
        self.observed["cases"].append(close_case)
        closing_agent, closing_state = self._register_agent("shell", "spawn-close-" + self.token)
        closing_agent.start()
        close_release = self.artifacts / ("release-close-" + self.token)
        close_completed = self.artifacts / ("completed-close-" + self.token)
        close_child_state = self._register_child("close-with-child", close_release, close_completed)
        close_command = self._gated_command(close_release, close_completed)
        close_create = self._create(closing_agent, close_command, cwd=str(self.root))
        self._capture(close_case, "shell.create gated before close", close_create)
        close_result = close_create.get("result") or {}
        close_pid = close_result.get("pid")
        close_child_state["pid"] = close_pid
        close_case["pidWitness"] = self._proc_witness(close_pid) if isinstance(close_pid, int) and close_pid > 0 else {"pid": close_pid, "exists": False}
        close_case["artifacts"].update({"release": str(close_release), "completed": str(close_completed), "command": close_command})
        self._save()
        self.assertTrue(close_create.get("ok"))
        self.assertTrue(close_case["pidWitness"]["exists"])
        close_receipt = closing_agent.close()
        closing_state["receipt"] = close_receipt
        close_case["cleanup"] = self._agent_receipt_failures(close_receipt, "spawn-close-" + self.token)
        self._capture(close_case, "agent.close with gated child", {"receipt": close_receipt})
        self.assertFalse(close_case["cleanup"], "; ".join(close_case["cleanup"]))
        close_gone = self._wait_pid_gone(close_pid)
        close_case["artifacts"].update({"pidGoneAfterClose": close_gone, "completedAfterClose": close_completed.exists(), "releaseAfterClose": close_release.exists()})
        self._save()
        self.assertTrue(close_gone)
        self.assertFalse(close_completed.exists())
        self.assertFalse(close_release.exists())

        fixture_after = self._fixture_state()
        self.observed["fixtureAfter"] = fixture_after
        self._save()
        self.assertEqual(fixture_after, fixture_before)


if __name__ == "__main__":
    unittest.main()
