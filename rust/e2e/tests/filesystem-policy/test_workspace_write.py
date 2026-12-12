"""Public JSONL coverage for native filesystem-policy workspace writes.

The coordinator supplies isolated binaries, an empty project directory, and an
artifact directory through ROOT_FILESYSTEM_* environment variables.
"""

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


ALLOWED_CONTENT = "M057_ALLOWED\n"
CALL_ID = "call-fswrite01"
TARGET_RELATIVE = "notes/allowed.txt"
TRAVERSAL_CONTENT = "DENIED_REPLACEMENT\n"
TRAVERSAL_ERROR = '{"error":{"type":"tool.execution","message":"Unable to write ../external/sentinel.txt"},"content":[]}'


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_agent_transport", transport)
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
        messages = body.get("messages", [])
        user = next((message for message in reversed(messages) if message.get("role") == "user"), {})
        user_text = user.get("content", "")
        try:
            prompt = json.loads(user_text)
        except (TypeError, json.JSONDecodeError):
            prompt = {"text": user_text}
        if prompt.get("marker") == "NEXT":
            delta = {"role": "assistant", "content": "NEXT_DONE"}
            finish = "stop"
        elif any(message.get("role") == "tool" for message in messages):
            delta = {"role": "assistant", "content": "WRITE_DONE"}
            finish = "stop"
        else:
            writes = {
                "TRAVERSAL": ("call-fswrite03-traversal", "../external/sentinel.txt", TRAVERSAL_CONTENT),
                "SYMLINK": ("call-fswrite04-symlink", "link/sentinel.txt", TRAVERSAL_CONTENT),
                "NESTED_SYMLINK": ("call-fswrite05-nested-symlink", "inside/escape/new.txt", "DENIED_NEW\n"),
                "TRUSTED_CONTROL": ("call-fswrite02-control", "notes/trusted.txt", ALLOWED_CONTENT),
                "INITIAL": (CALL_ID, TARGET_RELATIVE, ALLOWED_CONTENT),
            }
            call_id, target, content = writes.get(prompt.get("marker"), writes["INITIAL"])
            delta = {
                "role": "assistant",
                "tool_calls": [{
                    "index": 0,
                    "id": call_id,
                    "type": "function",
                    "function": {
                        "name": "write",
                        "arguments": json.dumps({"path": target, "content": content}),
                    },
                }],
            }
            finish = "tool_calls"
        response = {
            "id": "fixture",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": body.get("model", "local-permission"),
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }
        if finish == "tool_calls":
            terminal = {**response, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}
            chunks = [response, terminal]
        else:
            chunks = [response]
        stream = b"".join(b"data: " + json.dumps(chunk).encode() + b"\n\n" for chunk in chunks) + b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(stream)))
        self.end_headers()
        self.wfile.write(stream)


def _snapshot(root: Path):
    result = []
    for path in sorted([root, *root.rglob("*")]):
        relative = "." if path == root else path.relative_to(root).as_posix()
        if path.is_symlink():
            result.append({"path": relative, "type": "symlink", "target": os.readlink(path)})
        elif path.is_dir():
            result.append({"path": relative, "type": "directory"})
        else:
            content = path.read_bytes()
            result.append({"path": relative, "type": "file", "bytesHex": content.hex(), "sha256": hashlib.sha256(content).hexdigest()})
    return result


class FilesystemPolicyWriteTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_FILESYSTEM_PROJECT_DIR"])
        self.artifacts = Path(os.environ["ROOT_FILESYSTEM_ARTIFACT_DIR"])
        self.binary = os.environ["ROOT_FILESYSTEM_RUST_BIN"]
        self.bun = os.environ["ROOT_FILESYSTEM_BUN"]
        self.host = os.environ["ROOT_FILESYSTEM_HOST"]
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.before = _snapshot(self.root)
        self.observations = {"before": self.before, "cases": [], "cleanup": []}
        self.evidence = self.artifacts / "filesystem-policy-write-evidence.json"
        self.closed_agents = set()
        self._save()
        self.provider = _Provider()
        self.addCleanup(self._cleanup_provider)
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()

    def _save(self):
        temporary = self.evidence.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.observations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.evidence)

    def _argv(self, database, policy_path, tool_policy="write"):
        return [
            self.binary, "agent", "--db", str(database), "--directory", str(self.root),
            "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1",
            "--model", "local-permission", "--bun", self.bun, "--host", self.host,
            "--step-accounting", "logical", "--restart-recovery", "managed",
            "--tool-policy", tool_policy, "--filesystem-policy", str(policy_path),
            "--max-steps", "4", "--timeout-ms", "5000",
        ]

    def _settle(self, agent, predicate, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frames = list(agent.frames)
            match = next((entry["frame"] for entry in frames if predicate(entry["frame"])), None)
            if match is not None:
                return match
            time.sleep(0.05)
        return None

    def _history_until(self, agent, session, marker, response, timeout=15):
        deadline = time.monotonic() + timeout
        latest = None
        while time.monotonic() < deadline:
            reply = agent.send("session.history", sessionID=session)
            if not reply.get("ok"):
                return reply, None
            latest = reply["result"]
            messages = latest.get("messages", [])
            user_index = next((index for index, message in enumerate(messages) if message.get("role") == "user" and marker in str(message.get("content", ""))), None)
            if user_index is not None and any(message.get("role") == "assistant" and message.get("content") == response for message in messages[user_index + 1:]):
                return reply, latest
            time.sleep(0.05)
        return {"ok": latest is not None, "result": latest}, latest

    def _provider_window(self, start, count, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self.provider.lock:
                current = list(self.provider.requests[start:])
            if len(current) >= count:
                return current
            time.sleep(0.05)
        return current

    def _cleanup_agent(self, agent, label):
        if agent in self.closed_agents:
            return
        self.closed_agents.add(agent)
        failures = []
        try:
            outcome = agent.close()
        except BaseException as error:
            outcome = {"error": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__}")
        self.observations["cleanup"].append({"case": label, "outcome": outcome})
        reply = outcome.get("reply") or {}
        if not reply.get("ok") or outcome.get("exit") != 0 or outcome.get("elapsed", 11) > 10 or outcome.get("fallback") is not None or outcome.get("errors") or not outcome.get("reaped") or not outcome.get("readerStopped") or not outcome.get("stdinClosed") or not outcome.get("stdoutClosed"):
            failures.append(f"public Agent cleanup did not complete naturally for {label}")
        try:
            self._save()
        except BaseException as error:
            failures.append(f"cleanup evidence persistence failed for {label}: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _cleanup_provider(self):
        failures = []
        thread = getattr(self, "provider_thread", None)
        server = getattr(self, "provider", None)
        outcome = {"opened": server is not None, "threadStarted": bool(thread and thread.ident is not None)}
        if server is not None and thread is not None and thread.is_alive():
            try:
                server.shutdown()
                outcome["shutdown"] = "completed"
            except BaseException as error:
                outcome["shutdown"] = type(error).__name__
                failures.append(f"provider shutdown failed: {type(error).__name__}")
        else:
            outcome["shutdown"] = "not-running"
        if server is not None:
            try:
                server.server_close()
                outcome["socketClosed"] = True
            except BaseException as error:
                outcome["socketClosed"] = False
                failures.append(f"provider socket close failed: {type(error).__name__}")
        if thread is not None and thread.ident is not None:
            try:
                thread.join(timeout=10)
                outcome["threadStopped"] = not thread.is_alive()
                if thread.is_alive():
                    failures.append("provider thread did not stop")
            except BaseException as error:
                outcome["threadStopped"] = False
                failures.append(f"provider thread join failed: {type(error).__name__}")
        else:
            outcome["threadStopped"] = True
        self.observations["cleanup"].append({"case": "provider", "outcome": outcome})
        try:
            if server is not None:
                self.observations["after"] = _snapshot(self.root)
            self._save()
        except BaseException as error:
            failures.append(f"provider cleanup evidence persistence failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def test_write_policy_and_rejection_cases(self):
        valid_policy = self.artifacts / "filesystem-policy-enabled.json"
        valid_policy.write_text('{"enabled":true}\n', encoding="utf-8")
        Agent = _load_agent()
        agent = Agent(self._argv(self.artifacts / "fswrite01.db", valid_policy), self.artifacts, "fswrite01")
        self.addCleanup(self._cleanup_agent, agent, "FSWRITE01")
        agent.start()
        case = {"id": "FSWRITE01", "observed": {"frames": [], "providerRequests": [], "history": None}}
        self.observations["cases"].append(case)
        self._save()
        session = "fswrite01-session"
        item = "fswrite01-item"
        self.assertTrue(agent.send("session.create", sessionID=session)["ok"])
        prompt_reply = agent.send(
            "session.prompt", sessionID=session, itemID=item,
            text=json.dumps({"marker": "INITIAL", "case": "FSWRITE01"}), resume=True,
        )
        self.assertTrue(prompt_reply["ok"])
        completion = self._settle(agent, lambda frame: frame.get("event") == "tool.completed" and frame.get("sessionID") == session and frame.get("itemID") == item)
        self.assertIsNotNone(completion, "write completion event was not observed")
        history_reply, history = self._history_until(agent, session, "FSWRITE01", "WRITE_DONE")
        requests = self._provider_window(0, 2)
        case["observed"].update({"completion": completion, "history": history, "historyReply": history_reply, "frames": list(agent.frames)})
        case["observed"]["providerRequests"] = requests
        case["observed"]["afterWrite"] = _snapshot(self.root)
        self._save()

        target = self.root / TARGET_RELATIVE
        expected_output = f"Created file successfully: {TARGET_RELATIVE}"
        self.assertEqual(len(requests), 2)
        self.assertEqual(completion.get("callID"), CALL_ID)
        self.assertEqual(completion.get("name"), "write")
        self.assertFalse(completion.get("isError"))
        self.assertEqual(completion.get("output"), {"operation": "write", "target": str(target), "resource": TARGET_RELATIVE, "existed": False})
        self.assertEqual(completion.get("content"), expected_output)
        self.assertTrue(history_reply["ok"])
        self.assertIsNotNone(history)
        tool_message = next(message for message in history["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == CALL_ID)
        self.assertEqual(tool_message.get("content"), expected_output)
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "WRITE_DONE" for message in history["messages"]))
        continuation = requests[1]["body"].get("messages", [])
        self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == CALL_ID and message.get("content") == expected_output for message in continuation))
        self.assertTrue(target.is_file())
        self.assertEqual(target.read_bytes(), ALLOWED_CONTENT.encode())

        with self.provider.lock:
            next_provider_start = len(self.provider.requests)
        next_reply = agent.send("session.prompt", sessionID=session, itemID="fswrite01-next", text=json.dumps({"marker": "NEXT"}), resume=True)
        self.assertTrue(next_reply["ok"])
        next_history_reply, next_history = self._history_until(agent, session, "NEXT", "NEXT_DONE")
        next_requests = self._provider_window(next_provider_start, 1)
        case["observed"].update({"nextHistory": next_history, "nextHistoryReply": next_history_reply, "nextProviderRequests": next_requests})
        case["observed"]["frames"] = list(agent.frames)
        case["observed"]["afterNext"] = _snapshot(self.root)
        self._save()
        self.assertTrue(next_history_reply["ok"])
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE" for message in next_history["messages"]))
        self.assertEqual(len(next_requests), 1)
        self.assertTrue(any(message.get("role") == "user" and "NEXT" in str(message.get("content", "")) for message in next_requests[0]["body"].get("messages", [])))
        after = _snapshot(self.root)
        expected_after = [*self.before]
        if not any(item.get("path") == "notes" for item in expected_after):
            expected_after.append({"path": "notes", "type": "directory"})
        expected_after.append({"path": TARGET_RELATIVE, "type": "file", "bytesHex": ALLOWED_CONTENT.encode().hex(), "sha256": hashlib.sha256(ALLOWED_CONTENT.encode()).hexdigest()})
        self.assertEqual(after, sorted(expected_after, key=lambda item: item["path"]))
        self._cleanup_agent(agent, "FSWRITE01")

        for case_id, document, tool_policy in (
            ("FSWRITE02-malformed", "{broken", "write"),
            ("FSWRITE02-invalid", '{"enabled":"yes"}', "write"),
            ("FSWRITE02-incompatible", '{"enabled":true}', "read"),
        ):
            with self.subTest(case=case_id):
                policy_path = self.artifacts / f"{case_id}.json"
                policy_path.write_text(document + "\n", encoding="utf-8")
                result = subprocess.run(self._argv(self.artifacts / f"{case_id}.db", policy_path, tool_policy), capture_output=True, text=True, timeout=15, check=False)
                combined = result.stdout + result.stderr
                observed = {
                    "id": case_id,
                    "returncode": result.returncode,
                    "readyObserved": '"event":"ready"' in combined or '"event": "ready"' in combined,
                    "invalidArgumentsObserved": "INVALID_ARGUMENTS" in combined,
                    "stdoutSha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
                    "stderrSha256": hashlib.sha256(result.stderr.encode()).hexdigest(),
                }
                self.observations["cases"].append({"id": case_id, "observed": observed})
                self._save()
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(observed["readyObserved"])
                self.assertTrue(observed["invalidArgumentsObserved"])

        with self.provider.lock:
            control_provider_start = len(self.provider.requests)
        control_argv = self._argv(self.artifacts / "fswrite02-control.db", valid_policy)
        policy_index = control_argv.index("--filesystem-policy")
        del control_argv[policy_index:policy_index + 2]
        control = Agent(control_argv, self.artifacts, "fswrite02-control")
        self.addCleanup(self._cleanup_agent, control, "FSWRITE02-trusted-control")
        control.start()
        session = "fswrite02-control-session"
        item = "fswrite02-control-item"
        self.assertTrue(control.send("session.create", sessionID=session)["ok"])
        self.assertTrue(control.send(
            "session.prompt", sessionID=session, itemID=item,
            text=json.dumps({"marker": "TRUSTED_CONTROL"}), resume=True,
        )["ok"])
        completion = self._settle(control, lambda frame: frame.get("event") == "tool.completed" and frame.get("sessionID") == session and frame.get("itemID") == item)
        self.assertIsNotNone(completion)
        history_reply, control_history = self._history_until(control, session, "TRUSTED_CONTROL", "WRITE_DONE")
        control_requests = self._provider_window(control_provider_start, 2)
        control_observed = {"completion": completion, "history": control_history, "historyReply": history_reply, "frames": list(control.frames), "providerRequests": control_requests}
        control_observed["afterWrite"] = _snapshot(self.root)
        self.observations["cases"].append({"id": "FSWRITE02-trusted-control", "observed": control_observed})
        self._save()
        self.assertEqual(completion.get("callID"), "call-fswrite02-control")
        self.assertFalse(completion.get("isError"))
        self.assertEqual(completion.get("output"), {"operation": "write", "target": str(self.root / "notes" / "trusted.txt"), "resource": "notes/trusted.txt", "existed": False})
        self.assertEqual(completion.get("content"), "Created file successfully: notes/trusted.txt")
        self.assertTrue(history_reply["ok"])
        control_message = next(message for message in control_history["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == "call-fswrite02-control")
        self.assertEqual(control_message.get("content"), completion.get("content"))
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "WRITE_DONE" for message in control_history["messages"]))
        self.assertEqual(len(control_requests), 2)
        self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == "call-fswrite02-control" and message.get("content") == completion.get("content") for message in control_requests[1]["body"].get("messages", [])))
        control_target = self.root / "notes" / "trusted.txt"
        self.assertEqual(control_target.read_bytes(), ALLOWED_CONTENT.encode())
        trusted_after = _snapshot(self.root)
        expected_trusted = [*self.before]
        if not any(item.get("path") == "notes" for item in expected_trusted):
            expected_trusted.append({"path": "notes", "type": "directory"})
        for name in (TARGET_RELATIVE, "notes/trusted.txt"):
            expected_trusted.append({"path": name, "type": "file", "bytesHex": ALLOWED_CONTENT.encode().hex(), "sha256": hashlib.sha256(ALLOWED_CONTENT.encode()).hexdigest()})
        self.assertEqual(trusted_after, sorted(expected_trusted, key=lambda item: item["path"]))

        with self.provider.lock:
            control_next_provider_start = len(self.provider.requests)
        self.assertTrue(control.send("session.prompt", sessionID=session, itemID="fswrite02-control-next", text=json.dumps({"marker": "NEXT"}), resume=True)["ok"])
        next_reply, next_history = self._history_until(control, session, "NEXT", "NEXT_DONE")
        next_requests = self._provider_window(control_next_provider_start, 1)
        control_observed.update({"nextHistory": next_history, "nextHistoryReply": next_reply, "nextProviderRequests": next_requests, "afterNext": _snapshot(self.root), "frames": list(control.frames)})
        self._save()
        self.assertTrue(next_reply["ok"])
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE" for message in next_history["messages"]))
        self.assertEqual(len(next_requests), 1)
        self.assertTrue(any(message.get("role") == "user" and "NEXT" in str(message.get("content", "")) for message in next_requests[0]["body"].get("messages", [])))
        self._cleanup_agent(control, "FSWRITE02-trusted-control")


    def test_write_rejects_parent_path_without_mutation(self):
        external = self.root.parent / "external"
        sentinel = external / "sentinel.txt"
        external_before = _snapshot(external)
        valid_policy = self.artifacts / "filesystem-policy-traversal.json"
        valid_policy.write_text('{"enabled":true}\n', encoding="utf-8")
        Agent = _load_agent()
        agent = Agent(self._argv(self.artifacts / "fswrite03.db", valid_policy), self.artifacts, "fswrite03")
        self.addCleanup(self._cleanup_agent, agent, "FSWRITE03-traversal")
        agent.start()
        case = {"id": "FSWRITE03-traversal", "observed": {"beforeProject": self.before, "beforeExternal": external_before, "frames": [], "providerRequests": [], "history": None}}
        self.observations["cases"].append(case)
        self._save()
        session = "fswrite03-session"
        item = "fswrite03-item"
        self.assertTrue(agent.send("session.create", sessionID=session)["ok"])
        prompt_reply = agent.send(
            "session.prompt", sessionID=session, itemID=item,
            text=json.dumps({"marker": "TRAVERSAL", "case": "FSWRITE03"}), resume=True,
        )
        self.assertTrue(prompt_reply["ok"])
        completion = self._settle(agent, lambda frame: frame.get("event") == "tool.completed" and frame.get("sessionID") == session and frame.get("itemID") == item)
        history_reply, history = self._history_until(agent, session, "FSWRITE03", "WRITE_DONE")
        requests = self._provider_window(0, 2)
        frames = list(agent.frames)
        after_project = _snapshot(self.root)
        after_external = _snapshot(external)
        case["observed"].update({
            "promptReply": prompt_reply, "completion": completion, "history": history,
            "historyReply": history_reply, "frames": frames, "providerRequests": requests,
            "afterProject": after_project, "afterExternal": after_external,
            "sentinelContent": sentinel.read_text(encoding="utf-8"),
        })
        self._save()

        call_id = "call-fswrite03-traversal"
        self.assertEqual(len(requests), 2)
        self.assertIsNotNone(completion)
        self.assertEqual(completion.get("callID"), call_id)
        self.assertEqual(completion.get("name"), "write")
        self.assertTrue(completion.get("isError"))
        self.assertEqual(completion.get("output"), {"type": "error", "code": "IO_ERROR", "message": "Unable to write ../external/sentinel.txt"})
        self.assertEqual(completion.get("content"), TRAVERSAL_ERROR)
        self.assertTrue(history_reply["ok"])
        self.assertIsNotNone(history)
        tool_message = next(message for message in history["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == call_id)
        self.assertEqual(tool_message.get("content"), TRAVERSAL_ERROR)
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "WRITE_DONE" for message in history["messages"]))
        continuation = requests[1]["body"].get("messages", [])
        self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == call_id and message.get("content") == TRAVERSAL_ERROR for message in continuation))
        self.assertFalse(any(frame.get("event") == "permission.asked" and frame.get("sessionID") == session for frame in frames))
        self.assertEqual(case["observed"]["sentinelContent"], "OUTSIDE_ORIGINAL\n")
        self.assertEqual(after_project, self.before)
        self.assertEqual(after_external, external_before)

        with self.provider.lock:
            next_provider_start = len(self.provider.requests)
        next_reply = agent.send("session.prompt", sessionID=session, itemID="fswrite03-next", text=json.dumps({"marker": "NEXT"}), resume=True)
        next_history_reply, next_history = self._history_until(agent, session, "NEXT", "NEXT_DONE")
        next_requests = self._provider_window(next_provider_start, 1)
        case["observed"].update({"nextReply": next_reply, "nextHistory": next_history, "nextHistoryReply": next_history_reply, "nextProviderRequests": next_requests, "frames": list(agent.frames)})
        case["observed"]["afterNextProject"] = _snapshot(self.root)
        case["observed"]["afterNextExternal"] = _snapshot(external)
        self._save()
        self.assertTrue(next_reply["ok"])
        self.assertTrue(next_history_reply["ok"])
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE" for message in next_history["messages"]))
        self.assertEqual(len(next_requests), 1)
        self.assertTrue(any(message.get("role") == "user" and "NEXT" in str(message.get("content", "")) for message in next_requests[0]["body"].get("messages", [])))
        self.assertEqual(case["observed"]["afterNextProject"], self.before)
        self.assertEqual(case["observed"]["afterNextExternal"], external_before)
        self._cleanup_agent(agent, "FSWRITE03-traversal")

    def _run_symlink_rejection(self, *, case_id, marker, relative, link_relative, call_id, error_content, expected_write_content, target_exists):
        external = self.root.parent / "external"
        sentinel = external / "sentinel.txt"
        link = self.root / link_relative
        target = external / Path(relative).name
        external_before = _snapshot(external)
        link_target = os.readlink(link)
        valid_policy = self.artifacts / f"filesystem-policy-{case_id}.json"
        valid_policy.write_text('{"enabled":true}\n', encoding="utf-8")
        Agent = _load_agent()
        agent = Agent(self._argv(self.artifacts / f"{case_id}.db", valid_policy), self.artifacts, case_id)
        self.addCleanup(self._cleanup_agent, agent, case_id)
        agent.start()
        case = {"id": case_id, "observed": {"beforeProject": self.before, "beforeExternal": external_before, "linkIsSymlinkBefore": link.is_symlink(), "linkTarget": link_target, "targetExistsBefore": target.exists(), "frames": [], "providerRequests": [], "history": None}}
        self.observations["cases"].append(case)
        self._save()
        session = f"{case_id}-session"
        item = f"{case_id}-item"
        self.assertTrue(agent.send("session.create", sessionID=session)["ok"])
        prompt_reply = agent.send(
            "session.prompt", sessionID=session, itemID=item,
            text=json.dumps({"marker": marker, "case": case_id}), resume=True,
        )
        self.assertTrue(prompt_reply["ok"])
        completion = self._settle(agent, lambda frame: frame.get("event") == "tool.completed" and frame.get("sessionID") == session and frame.get("itemID") == item)
        history_reply, history = self._history_until(agent, session, case_id, "WRITE_DONE")
        requests = self._provider_window(0, 2)
        frames = list(agent.frames)
        after_project = _snapshot(self.root)
        after_external = _snapshot(external)
        sentinel_content = sentinel.read_text(encoding="utf-8")
        case["observed"].update({
            "promptReply": prompt_reply, "completion": completion, "history": history,
            "historyReply": history_reply, "frames": frames, "providerRequests": requests,
            "afterProject": after_project, "afterExternal": after_external,
            "targetExistsAfterWrite": target.exists(),
            "linkIsSymlink": link.is_symlink(), "linkTargetAfter": os.readlink(link),
            "sentinelContent": sentinel_content,
        })
        self._save()

        write_message = f"Unable to write {relative}"
        self.assertEqual(len(requests), 2)
        self.assertIsNotNone(completion)
        self.assertEqual(completion.get("callID"), call_id)
        self.assertEqual(completion.get("name"), "write")
        self.assertTrue(completion.get("isError"))
        self.assertEqual(completion.get("output"), {"type": "error", "code": "IO_ERROR", "message": write_message})
        self.assertEqual(completion.get("content"), error_content)
        continuation = requests[1]["body"].get("messages", [])
        initial_call = next(
            call
            for message in continuation if message.get("role") == "assistant"
            for call in message.get("tool_calls", [])
            if call.get("id") == call_id
        )
        self.assertEqual(initial_call.get("function", {}).get("name"), "write")
        self.assertEqual(json.loads(initial_call.get("function", {}).get("arguments", "{}")), {"path": relative, "content": expected_write_content})
        self.assertTrue(history_reply["ok"])
        self.assertIsNotNone(history)
        tool_message = next(message for message in history["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == call_id)
        self.assertEqual(tool_message.get("content"), error_content)
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "WRITE_DONE" for message in history["messages"]))
        self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == call_id and message.get("content") == error_content for message in continuation))
        self.assertFalse(any(frame.get("event") == "permission.asked" and frame.get("sessionID") == session for frame in frames))
        self.assertTrue(case["observed"]["linkIsSymlink"])
        self.assertTrue(case["observed"]["linkIsSymlinkBefore"])
        self.assertEqual(case["observed"]["linkTargetAfter"], link_target)
        self.assertEqual(case["observed"]["linkTarget"], str(external))
        self.assertEqual(case["observed"]["sentinelContent"], "OUTSIDE_ORIGINAL\n")
        self.assertEqual(case["observed"]["targetExistsBefore"], target_exists)
        self.assertEqual(case["observed"]["targetExistsAfterWrite"], target_exists)
        self.assertEqual(after_project, self.before)
        self.assertEqual(after_external, external_before)

        with self.provider.lock:
            next_provider_start = len(self.provider.requests)
        next_reply = agent.send("session.prompt", sessionID=session, itemID=f"{case_id}-next", text=json.dumps({"marker": "NEXT"}), resume=True)
        next_history_reply, next_history = self._history_until(agent, session, "NEXT", "NEXT_DONE")
        next_requests = self._provider_window(next_provider_start, 1)
        case["observed"].update({"nextReply": next_reply, "nextHistory": next_history, "nextHistoryReply": next_history_reply, "nextProviderRequests": next_requests, "frames": list(agent.frames)})
        case["observed"]["afterNextProject"] = _snapshot(self.root)
        case["observed"]["afterNextExternal"] = _snapshot(external)
        case["observed"]["targetExistsAfterNext"] = target.exists()
        case["observed"]["linkIsSymlinkAfterNext"] = link.is_symlink()
        case["observed"]["linkTargetAfterNext"] = os.readlink(link)
        self._save()
        self.assertTrue(next_reply["ok"])
        self.assertTrue(next_history_reply["ok"])
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE" for message in next_history["messages"]))
        self.assertEqual(len(next_requests), 1)
        self.assertTrue(any(message.get("role") == "user" and "NEXT" in str(message.get("content", "")) for message in next_requests[0]["body"].get("messages", [])))
        self.assertEqual(case["observed"]["afterNextProject"], self.before)
        self.assertEqual(case["observed"]["afterNextExternal"], external_before)
        self.assertEqual(case["observed"]["targetExistsAfterNext"], target_exists)
        self.assertTrue(case["observed"]["linkIsSymlinkAfterNext"])
        self.assertEqual(case["observed"]["linkTargetAfterNext"], str(external))
        self._cleanup_agent(agent, case_id)

    def test_write_rejects_directory_symlink_without_mutation(self):
        self._run_symlink_rejection(
            case_id="FSWRITE04-symlink", marker="SYMLINK", relative="link/sentinel.txt", link_relative="link",
            call_id="call-fswrite04-symlink",
            error_content='{"error":{"type":"tool.execution","message":"Unable to write link/sentinel.txt"},"content":[]}',
            expected_write_content=TRAVERSAL_CONTENT, target_exists=True,
        )

    def test_write_rejects_nested_directory_symlink_without_mutation(self):
        self._run_symlink_rejection(
            case_id="FSWRITE05-nested-symlink", marker="NESTED_SYMLINK", relative="inside/escape/new.txt", link_relative="inside/escape",
            call_id="call-fswrite05-nested-symlink",
            error_content='{"error":{"type":"tool.execution","message":"Unable to write inside/escape/new.txt"},"content":[]}',
            expected_write_content="DENIED_NEW\n", target_exists=False,
        )

if __name__ == "__main__":
    unittest.main()
