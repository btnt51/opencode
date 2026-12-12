"""Native permission-gate integration contract tests (PERM01–06,17).

The coordinator runs these tests against the supplied Rust agent. The authoring
agent intentionally performs syntax-only validation.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


ROOT = pathlib.Path(__file__).resolve().parents[4]
SPEC = ROOT / "specs"
AGENT_MODULE = ROOT / "rust/e2e/tests/native-search/test_search.py"
_AGENT_SPEC = importlib.util.spec_from_file_location("native_agent_transport", AGENT_MODULE)
if _AGENT_SPEC is None or _AGENT_SPEC.loader is None:
    raise RuntimeError("approved Agent transport could not be imported")
_AGENT_MODULE = importlib.util.module_from_spec(_AGENT_SPEC)
_AGENT_SPEC.loader.exec_module(_AGENT_MODULE)
Agent = _AGENT_MODULE.Agent

EXPECTED = {
    "PERM01": {"effect": "write", "bytes": {"cases/nested/deep/input.txt": "written\n"}, "pending": [], "terminal": "completed"},
    "PERM02": {"bytes": {"cases/edit.txt": "old\n"}, "classification": "PERMISSION_DENIED", "pending": []},
    "PERM03": {"bytes": {"cases/edit.txt": "new\n"}, "terminal": "completed"},
    "PERM04": {"asks": 2, "saved": [], "decisions": ["once", "once"]},
    "PERM05": {"bytes": {"cases/write.txt": "old\n"}, "terminal": "interrupted", "ordinaryContinuation": False},
    "PERM06": {"bytes": {"cases/write.txt": "old\n"}, "classification": "PERMISSION_CORRECTED", "terminal": "completed"},
    "PERM07": {"saved": [{"action": "edit", "resource": "*"}], "releasedSessions": ["session-perm07a", "session-perm07b"], "staleReply": "PERMISSION_NOT_FOUND", "thirdWrite": "saved-grant-no-ask"},
    "PERM08": {"bytes": {"edit/locked.txt": "old\n"}, "classification": "PERMISSION_DENIED", "saved": [{"action": "edit", "resource": "*"}]},
    "PERM09": {"asks": 2, "savedAfter": [], "removeMissing": "success"},
    "PERM10": {"savedAfterRestart": [{"action": "edit", "resource": "*"}], "sessionRuleSurvives": True, "otherNamespaceSaved": []},
    "PERM11": {"pendingAfterInterrupt": [], "staleReply": "PERMISSION_NOT_FOUND", "freshRequest": True},
    "PERM12": {"bytes": {"cases/close.txt": "old\n"}, "pendingIsEphemeral": True},
    "PERM13": {"bytes": {"cases/a.txt": "new a\n", "cases/b.txt": "new b\n"}, "asks": 1},
    "PERM14": {"pending": [], "bytes": {"cases/a.txt": "actual\n"}, "preparationFailure": True},
    "PERM15": {"sameSessionPendingAfterReject": [], "otherSessionStillPending": True},
    "PERM17": {"asks": 2, "afterFirst": "new\nkeep\n", "afterNoMatch": "new\nkeep\n", "terminal": "completed", "saved": []},
}

EXPECTED_TOOL_ERROR_CONTENT = {
    "P02": '{"error":{"type":"permission.rejected","message":"Permission denied: edit"},"content":[]}',
    "P06": '{"error":{"type":"tool.execution","message":"Unable to write cases/write.txt"},"content":[]}',
    "P08": '{"error":{"type":"permission.rejected","message":"Permission denied: edit"},"content":[]}',
    "P14": '{"error":{"type":"tool.execution","message":"patch verification failed: Failed to find expected lines in cases/a.txt:\\nmissing"},"content":[]}',
    "P17B": '{"error":{"type":"tool.execution","message":"Could not find oldString in cases/edit.txt. It must match exactly, including whitespace and indentation."},"content":[]}',
}

EXPECTED_ABORTED_TOOL_CONTENT = '{"error":{"type":"aborted","message":"The user declined this tool call"},"content":[]}'
EXPECTED_INTERRUPTED_TOOL_CONTENT = '{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}'


def _env(name: str) -> str:
    value = os.environ.get(name)
    if not value or not pathlib.Path(value).is_absolute():
        raise RuntimeError(f"{name} must be an absolute path supplied by the coordinator")
    return value


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _latest_user_marker(request: dict) -> str:
    message = next((item for item in reversed(request.get("messages", [])) if item.get("role") == "user"), {})
    return str(message.get("content", "")).split(" ", 1)[0]


def _tree(root: pathlib.Path) -> dict[str, dict[str, str]]:
    result = {}
    if not root.exists():
        return result
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            result[rel] = {"type": "symlink", "target": os.readlink(path)}
        elif path.is_dir():
            result[rel] = {"type": "directory"}
        elif path.is_file():
            data = path.read_bytes()
            result[rel] = {"type": "file", "hex": data.hex(), "sha256": _hash(data)}
        else:
            result[rel] = {"type": "other"}
    return result


class Provider:
    """Deterministic local OpenAI-compatible SSE fixture."""

    def __init__(self):
        self.requests = []
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                request = json.loads(self.rfile.read(size))
                with owner.lock:
                    owner.requests.append(request)
                messages = request.get("messages", [])
                text = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
                marker = str(text).split(" ", 1)[0]
                spec = owner.calls.get(marker)
                completed = spec is not None and any(m.get("role") == "tool" and m.get("tool_call_id") == spec["id"] for m in messages)
                if completed:
                    chunks = _text_chunks("PERM_DONE", request.get("model", ""))
                elif spec is None:
                    chunks = _text_chunks("NEXT_DONE", request.get("model", ""))
                else:
                    chunks = _tool_chunks(spec, request.get("model", ""))
                body = "".join("data: " + json.dumps(chunk, separators=(",", ":")) + "\n\n" for chunk in chunks)
                body += "data: [DONE]\n\n"
                raw = body.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *_args):
                return

        self.calls = {}
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = None
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def start(self):
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def add(self, marker, name, args, call_id):
        self.calls[marker] = {"name": name, "args": args, "id": call_id}

    def close(self):
        errors = []
        if self.thread is not None:
            try:
                self.server.shutdown()
            except Exception as exc:  # preserve cleanup while reporting its outcome
                errors.append(f"provider shutdown: {type(exc).__name__}: {exc}")
        try:
            self.server.server_close()
        except Exception as exc:
            errors.append(f"provider server close: {type(exc).__name__}: {exc}")
        if self.thread is not None:
            try:
                self.thread.join(timeout=5)
            except Exception as exc:
                errors.append(f"provider thread join: {type(exc).__name__}: {exc}")
        if self.thread is not None and self.thread.is_alive():
            errors.append("provider thread did not stop")
        return {"threadStopped": self.thread is None or not self.thread.is_alive(), "errors": errors}


def _common(model):
    return {"id": "fixture", "object": "chat.completion.chunk", "created": 1, "model": model}


def _tool_chunks(spec, model):
    encoded = json.dumps(spec["args"], separators=(",", ":"))
    return [
        {**_common(model), "choices": [{"index": 0, "delta": {"role": "assistant", "tool_calls": [{"index": 0, "id": spec["id"], "type": "function", "function": {"name": spec["name"], "arguments": encoded}}]}, "finish_reason": None}]},
        {**_common(model), "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}},
    ]


def _text_chunks(text, model):
    return [
        {**_common(model), "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": None}]},
        {**_common(model), "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}},
    ]


class NativePermission(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.bin = _env("ROOT_PERMISSION_RUST_BIN")
        cls.bun = _env("ROOT_PERMISSION_BUN")
        cls.host = _env("ROOT_PERMISSION_HOST")
        cls.project = pathlib.Path(_env("ROOT_PERMISSION_PROJECT_DIR"))
        cls.artifacts = pathlib.Path(_env("ROOT_PERMISSION_ARTIFACT_DIR"))
        cls.artifacts.mkdir(parents=True, exist_ok=True)
        cls.manifest_path = cls.artifacts / "original-comparison-inputs.json"
        cls.manifest = {"version": 1, "resources": [], "profiles": [], "projectNamespaces": [], "cases": [], "cleanup": [], "rootOwnedHTTP": {"flow": 16, "status": "root-owned"}}
        if cls.manifest_path.exists():
            cls.manifest = json.loads(cls.manifest_path.read_text())
            cls.manifest["rootOwnedHTTP"] = {"flow": 16, "status": "root-owned"}
        if not any(case.get("id") == "PERM16" for case in cls.manifest.setdefault("cases", [])):
            cls.manifest["cases"].append({"id": "PERM16", "rootOwned": True, "status": "root-owned-http-os-flow"})
        cls.provider = Provider()
        cls.previous_env = {key: os.environ.get(key) for key in ("ROOT_PERMISSION_RUST_BIN", "ROOT_PERMISSION_BUN", "ROOT_PERMISSION_HOST", "ROOT_PERMISSION_PROJECT_DIR", "ROOT_PERMISSION_ARTIFACT_DIR")}
        cls.addClassCleanup(cls._finish_provider)
        cls.provider.start()

    @classmethod
    def _finish_provider(cls):
        provider_outcome = cls.provider.close()
        cls.manifest.setdefault("cleanup", []).append({"provider": provider_outcome, "environment": cls.previous_env})
        cls._save_manifest()

    @classmethod
    def _save_manifest(cls):
        temp = cls.manifest_path.with_suffix(".tmp")
        temp.write_text(json.dumps(cls.manifest, indent=2, sort_keys=True) + "\n")
        temp.replace(cls.manifest_path)

    def setUp(self):
        self.case_id = self._testMethodName.removeprefix("test_").split("_", 1)[0].upper()
        self.agents = []
        self.all_agents = []
        self.cleanup_outcomes = []
        self.initial_files = {}
        self.operation_log = []
        self.prompt_windows = []
        self.prompt_baselines = {}
        self.agent_info = {}
        self.provider_start_index = len(self.provider.requests)
        self.run_root = pathlib.Path(tempfile.mkdtemp(prefix="permission-", dir=self.artifacts))
        self.capture_dir = self.artifacts / (self.run_root.name + "-captures")
        self.capture_dir.mkdir()
        self.profile_dir = self.artifacts / (self.run_root.name + "-profiles")
        self.profile_dir.mkdir()
        self.project_root = self.project
        self.project_root.mkdir(parents=True, exist_ok=True)
        for child in self.project_root.iterdir():
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        self.db_root = self.run_root / "db"
        self.db_root.mkdir()

    def tearDown(self):
        failures = []
        method = self._testMethodName
        case_id = method.removeprefix("test_").split("_", 1)[0].upper()
        try:
            case = next((entry for entry in self.manifest.setdefault("cases", []) if entry.get("id") == case_id), None)
            if case is None:
                case = {"id": case_id, "rootOwned": False, "resetRecipe": {"root": str(self.project_root), "files": self.initial_files}}
                self.manifest["cases"].append(case)
            case["finalizationCapture"] = True
            case["actualBeforeCleanup"] = {"tree": _tree(self.project_root), "providerRequests": self.provider.requests[self.provider_start_index:],
                                           "operations": list(self.operation_log),
                                           "promptWindows": list(self.prompt_windows),
                                           "agents": [{"events": list(a.events), "frames": list(a.frames),
                                                       "stdout": str(a.output), "stderr": str(a.error_output)} for a in self.all_agents]}
            self._save_manifest()
        except Exception as exc:
            failures.append(f"pre-cleanup capture failed: {type(exc).__name__}: {exc}")
        for agent in reversed(self.agents):
            try:
                result = self._close_agent(agent)
                self.cleanup_outcomes.append(result)
                if not _natural_close(result):
                    failures.append(f"Agent close did not satisfy natural cleanup: {result}")
            except Exception as exc:
                failures.append(f"Agent close raised {type(exc).__name__}: {exc}")
        try:
            if self.run_root.exists():
                shutil.rmtree(self.run_root)
        except Exception as exc:
            failures.append(f"temporary cleanup raised {type(exc).__name__}: {exc}")
        try:
            self.manifest.setdefault("cleanup", []).append({"case": case_id, "agents": self.cleanup_outcomes, "temporaryRootRemoved": not self.run_root.exists(), "capturesRetained": self.capture_dir.exists()})
            self._save_manifest()
        except Exception as exc:
            failures.append(f"cleanup manifest write failed: {type(exc).__name__}: {exc}")
        if failures:
            self.fail("; ".join(failures))

    def _write(self, files, *, profile_label=None, database=None):
        if not self.initial_files:
            self.initial_files = dict(files)
        profile_label = profile_label or self.case_id.lower()
        database = database or self.db_root / f"{profile_label}.sqlite"
        for name, text in files.items():
            path = self.project_root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            before = path.read_bytes().hex() if path.exists() and path.is_file() else None
            path.write_text(text)
            self.operation_log.append({"caseID": self.case_id, "profileLabel": profile_label, "database": str(database), "projectRoot": str(self.project_root), "fixtureWrite": {"path": name, "beforeHex": before, "afterHex": text.encode().hex(), "sha256": _hash(text.encode())}})
            self._persist_controller_trace()

    def _config(self, project_id, rules):
        path = self.profile_dir / f"{project_id}-permission.json"
        path.write_text(json.dumps({"projectID": project_id, "agentRules": rules}, indent=2) + "\n")
        return path

    def _agent(self, label, *, policy="write", model="local-permission", rules=None, project_id=None, db=None, config=True):
        project_id = project_id or ("owned-" + label.replace("_", "-"))
        rules = rules if rules is not None else [{"action": "*", "resource": "*", "effect": "ask"}]
        config_path = self._config(project_id, rules) if config else None
        db = db or self.db_root / f"{label}.sqlite"
        argv = [self.bin, "agent", "--db", str(db), "--directory", str(self.project_root), "--base-url", self.provider.url, "--model", model, "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", policy, "--max-active-sessions", "2", "--max-steps", "4", "--timeout-ms", "5000"]
        if config_path:
            argv += ["--permission-config", str(config_path)]
        agent = Agent(argv, self.capture_dir, label)
        self.agents.append(agent)  # ownership is registered before start
        self.all_agents.append(agent)
        self.agent_info[id(agent)] = {"profileLabel": label, "database": str(db), "projectID": project_id, "toolPolicy": policy, "model": model}
        self.manifest["profiles"].append({"label": label, "argv": argv, "projectID": project_id, "agentRules": rules if config else None, "toolPolicy": policy, "model": model, "configPath": str(config_path) if config_path else None, "database": str(db)})
        self.manifest["projectNamespaces"].append(project_id)
        self._save_manifest()
        self.operation_log.append({**self.agent_info[id(agent)], "agentStart": {"status": "starting", "argv": argv}})
        self._persist_controller_trace()
        agent.start()
        self.operation_log.append({**self.agent_info[id(agent)], "agentStart": {"status": "ready"}})
        self._persist_controller_trace()
        return agent, project_id

    def _unsupported_argv(self, label):
        project_id = "owned-" + label
        rules = [{"action": "*", "resource": "*", "effect": "ask"}]
        config_path = self._config(project_id, rules)
        argv = [self.bin, "agent", "--db", str(self.db_root / f"{label}.sqlite"), "--directory", str(self.project_root), "--base-url", self.provider.url, "--model", "local-permission", "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", "echo-once", "--permission-config", str(config_path), "--max-steps", "4", "--timeout-ms", "5000"]
        self.manifest["profiles"].append({"label": label, "argv": argv, "projectID": project_id, "agentRules": rules, "toolPolicy": "echo-once", "model": "local-permission", "configPath": str(config_path), "database": str(self.db_root / f"{label}.sqlite")})
        self._save_manifest()
        self.operation_log.append({"profileLabel": label, "database": str(self.db_root / f"{label}.sqlite"), "startupProbe": {"argv": argv}})
        self._persist_controller_trace()
        return argv

    def _request(self, agent, op, **fields):
        started = time.monotonic()
        permission_operations = {"permission.request.list", "session.permission.list", "session.permission.get", "session.permission.reply", "session.permission.create", "permission.saved.list", "permission.saved.remove"}
        timeout = 2 if op in permission_operations else 15
        deadline = started + timeout
        request = {"op": op, **fields}
        info = self.agent_info.get(id(agent), {})
        try:
            reply = agent.send(op, _deadline=deadline, **fields)
            self.operation_log.append({**info, "request": request, "reply": reply, "elapsedSeconds": time.monotonic() - started, "deadlineSeconds": timeout})
            self._persist_controller_trace()
            return reply
        except Exception as exc:
            self.operation_log.append({**info, "request": request, "error": f"{type(exc).__name__}: {exc}", "elapsedSeconds": time.monotonic() - started, "deadlineSeconds": timeout})
            self._persist_controller_trace()
            raise

    def _prompt(self, agent, session, marker, item=None):
        item = item or ("item-" + marker.replace("_", "-"))
        before_history = self._history(agent, session)
        self.prompt_baselines[(session, item)] = {"tree": _tree(self.project_root), "history": before_history, "providerStart": len(self.provider.requests), "marker": marker}
        self.prompt_windows.append({"marker": marker, "sessionID": session, "itemID": item, "eventStart": len(agent.events), "frameStart": len(agent.frames), "providerStart": len(self.provider.requests)})
        return self._request(agent, "session.prompt", sessionID=session, itemID=item, text=marker + " run permission tool", resume=True)

    def _pending(self, agent, session=None):
        op = "session.permission.list" if session else "permission.request.list"
        fields = {"sessionID": session} if session else {}
        until = time.monotonic() + 15
        while time.monotonic() < until:
            reply = self._request(agent, op, **fields)
            if reply.get("ok") and reply.get("result"):
                requests = reply["result"]
                if session:
                    for request in requests:
                        window = next((entry for entry in reversed(self.prompt_windows) if entry["sessionID"] == session), None)
                        if window is None:
                            continue
                        baseline = self.prompt_baselines.get((session, window["itemID"]))
                        if baseline is None:
                            continue
                        tree = _tree(self.project_root)
                        history = self._history(agent, session)
                        marker = baseline["marker"]
                        windows = [entry for entry in self.provider.requests[baseline["providerStart"]:] if _latest_user_marker(entry) == marker]
                        before_messages = baseline["history"].get("messages", [])
                        after_messages = history.get("messages", [])
                        new_messages = after_messages[len(before_messages):]
                        events_at_ask = list(agent.events)
                        observation = {"sessionID": session, "itemID": window["itemID"], "request": request, "beforeTree": baseline["tree"], "treeAtAsk": tree, "historyBefore": baseline["history"], "historyAtAsk": history, "newMessagesAtAsk": new_messages, "providerRequestsAtAsk": windows, "eventsAtAsk": events_at_ask}
                        case = next(case for case in self.manifest.setdefault("cases", []) if case.get("id") == self.case_id)
                        case.setdefault("pendingObservations", []).append(observation)
                        self._save_manifest()
                        self.assertEqual(tree, baseline["tree"], "project files changed before permission decision")
                        self.assertEqual(len(windows), 1, "expected exactly one provider request before permission decision")
                        self.assertFalse(any(message.get("role") == "tool" for message in new_messages), "tool result appeared before permission decision")
                        self.assertNotIn("PERM_DONE", json.dumps(new_messages), "successful tool completion appeared before permission decision")
                        execution = history.get("lastExecution") or {}
                        self.assertFalse(execution.get("itemID") == window["itemID"] and execution.get("status") == "completed", "execution completed before permission decision")
                        self.assertFalse(any(event.get("frame", {}).get("event") == "tool.completed" and event.get("frame", {}).get("itemID") == window["itemID"] for event in events_at_ask), "tool completion event appeared before permission decision")
                        if request.get("action") == "read":
                            self.assertFalse(any(message.get("role") == "tool" for message in new_messages), "read content appeared before permission decision")
                            self.assertFalse(any(message.get("role") == "assistant" and message.get("content") for message in new_messages), "assistant content appeared before read approval")
                return requests
            time.sleep(0.05)
        self.fail(f"permission request did not become pending for {session}")

    def _close_agent(self, agent):
        info = self.agent_info.get(id(agent), {})
        try:
            result = agent.close()
            self.operation_log.append({**info, "close": result})
            self._persist_controller_trace()
            return result
        except Exception as exc:
            self.operation_log.append({**info, "closeError": f"{type(exc).__name__}: {exc}"})
            self._persist_controller_trace()
            raise

    def _reply(self, agent, session, request, decision, message=None):
        fields = {"sessionID": session, "requestID": request["id"], "decision": decision}
        if message is not None:
            fields["message"] = message
        return self._request(agent, "session.permission.reply", **fields)

    def _history(self, agent, session):
        result = self._request(agent, "session.history", sessionID=session)
        self.assertTrue(result.get("ok"), result)
        return result["result"]

    def _await(self, agent, session, item, statuses=("completed", "interrupted", "failed")):
        until = time.monotonic() + 15
        last = None
        while time.monotonic() < until:
            last = self._history(agent, session)
            execution = last.get("lastExecution") or {}
            if execution.get("itemID") == item and execution.get("status") in statuses:
                self._record_terminal_observation(agent, session, item, execution, last)
                if execution.get("status") == "completed":
                    self._assert_provider_completion(agent, session, item, last)
                return last
            time.sleep(0.05)
        self.fail(f"execution did not settle: {session}/{item}; last={last}")

    def _record_terminal_observation(self, agent, session, item, execution, history):
        baseline = self.prompt_baselines.get((session, item))
        marker = baseline["marker"] if baseline else None
        provider_window = [request for request in self.provider.requests[baseline["providerStart"]:] if _latest_user_marker(request) == marker] if baseline else []
        case = next((entry for entry in self.manifest.setdefault("cases", []) if entry.get("id") == self.case_id), None)
        if case is None:
            return
        case.setdefault("terminalObservations", []).append({"sessionID": session, "itemID": item, "execution": execution, "history": history, "tree": _tree(self.project_root), "events": list(agent.events), "providerWindow": provider_window, "marker": marker})
        self._save_manifest()

    def _assert_provider_completion(self, agent, session, item, history):
        baseline = self.prompt_baselines.get((session, item))
        self.assertIsNotNone(baseline, f"missing public prompt window for {session}/{item}")
        marker = baseline["marker"]
        calls = [request for request in self.provider.requests[baseline["providerStart"]:] if _latest_user_marker(request) == marker]
        previous_messages = baseline["history"].get("messages", [])
        current_messages = history.get("messages", [])
        new_messages = current_messages[len(previous_messages):]
        fixture = self.provider.calls.get(marker)
        if fixture is None:
            self.assertEqual(len(calls), 1)
            fresh_text = [message.get("content") for message in new_messages if message.get("role") == "assistant" and message.get("content")]
            self.assertEqual(fresh_text, ["NEXT_DONE"])
            return
        self.assertEqual(len(calls), 2, f"expected one tool request and one continuation for {marker}")
        linked_results = [message for message in calls[1].get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == fixture["id"]]
        self.assertEqual(len(linked_results), 1, f"tool result was not linked to {fixture['id']}")
        history_results = [message for message in current_messages if message.get("role") == "tool" and message.get("tool_call_id") == fixture["id"]]
        self.assertEqual(len(history_results), 1, f"durable tool result was not linked to {fixture['id']}")
        event_results = [event.get("frame", {}) for event in agent.events if event.get("frame", {}).get("event") == "tool.completed" and event.get("frame", {}).get("callID") == fixture["id"]]
        self.assertEqual(len(event_results), 1, f"completion event was not linked to {fixture['id']}")
        contents = [event_results[0].get("content"), history_results[0].get("content"), linked_results[0].get("content")]
        self.assertTrue(all(isinstance(content, str) for content in contents), "tool content was missing from a correlated public result")
        self.assertEqual(contents[0], contents[1])
        self.assertEqual(contents[1], contents[2])
        if marker in EXPECTED_TOOL_ERROR_CONTENT:
            self.assertEqual(contents[0], EXPECTED_TOOL_ERROR_CONTENT[marker])
        continuation_text = [message.get("content") for message in new_messages if message.get("role") == "assistant" and message.get("content")]
        self.assertEqual(continuation_text, ["PERM_DONE"])

    def _capture(self, case_id, agent, session, item, initial, expected, operations, start_frame=0):
        operations = operations if isinstance(operations, dict) else {"steps": operations}
        history = self._history(agent, session) if session else None
        case = {"id": case_id, "rootOwned": False, "resetRecipe": {"root": str(self.project_root), "files": initial}, "expected": expected, "operations": operations,
                "actual": {"tree": _tree(self.project_root), "operations": list(self.operation_log), "promptWindows": list(self.prompt_windows), "pending": self._request(agent, "permission.request.list"), "sessionPending": self._request(agent, "session.permission.list", sessionID=session) if session else None,
                           "events": list(agent.events), "history": history, "providerWindow": self.provider.requests[start_frame:], "frames": list(agent.frames), "captures": {"stdout": str(agent.output), "stdoutBytes": agent.output.stat().st_size if agent.output.exists() else None, "stderr": str(agent.error_output), "stderrBytes": agent.error_output.stat().st_size if agent.error_output.exists() else None}}}
        self.manifest["resources"].append({"root": str(self.project_root), "tree": _tree(self.project_root)})
        self._upsert_case(case)

    def _begin(self, case_id, *, files, policy, calls, rules=None, session_rules=None, model="local-permission", project_id=None, config=True):
        self._write(files)
        for marker, (tool, args, call_id) in calls.items():
            self.provider.add(marker, tool, args, call_id)
        profile_rules = rules if rules is not None else [{"action": "*", "resource": "*", "effect": "ask"}]
        self._upsert_case({"id": case_id.upper(), "rootOwned": False, "resetRecipe": {"root": str(self.project_root), "files": files}, "expected": EXPECTED.get(case_id.upper()), "pendingObservations": [], "actual": {},
                           "publicInputs": {"toolPolicy": policy, "model": model, "projectID": project_id or ("owned-" + case_id.replace("_", "-")), "agentRules": profile_rules,
                                            "sessionRules": session_rules or [], "toolCalls": [{"marker": marker, "name": tool, "arguments": args, "callID": call_id} for marker, (tool, args, call_id) in calls.items()]},
                           "operations": {"plannedPrompts": list(calls)}})
        agent, project_id = self._agent(case_id, policy=policy, model=model, rules=rules, project_id=project_id, config=config)
        session = "session-" + case_id.replace("_", "-")
        permissions = [{"action": rule["action"], "resource": rule.get("resource", rule.get("resources", ["*"])[0]), "effect": rule["effect"]} for rule in (session_rules or [])]
        created = self._request(agent, "session.create", sessionID=session, **({"permissions": permissions} if permissions else {}))
        self.assertTrue(created.get("ok"), created)
        return agent, session, project_id

    def _upsert_case(self, value):
        if "publicInputs" in value and "pendingObservations" not in value and "actual" not in value:
            value["pendingObservations"] = []
            value["actual"] = {}
        cases = self.manifest.setdefault("cases", [])
        existing = next((entry for entry in cases if entry.get("id") == value.get("id")), None)
        if existing is None:
            value.setdefault("operations", {})["controllerTrace"] = list(self.operation_log)
            cases.append(value)
        else:
            operations = {**existing.get("operations", {}), **value.get("operations", {})}
            operations["controllerTrace"] = list(self.operation_log)
            existing.update(value)
            existing["operations"] = operations
        self._save_manifest()

    def _persist_controller_trace(self):
        case = next((entry for entry in self.manifest.setdefault("cases", []) if entry.get("id") == self.case_id), None)
        if case is None:
            return
        case.setdefault("operations", {})["controllerTrace"] = list(self.operation_log)
        self._save_manifest()

    def _operations(self, case_id, session, item, requests, replies):
        return {"sessionID": session, "itemID": item, "requests": requests, "replies": replies}

    def test_perm01_configured_wildcard_allow_nested_path(self):
        files = {"cases/nested/deep/input.txt": "readable\n"}
        args = {"path": "cases/nested/deep/input.txt", "content": "written\n"}
        agent, session, _ = self._begin("perm01", files=files, policy="write", calls={"P01": ("write", args, "call-p01")}, rules=[{"action": "*", "resource": "*", "effect": "ask"}, {"action": "ed?t", "resource": "cases/*.txt", "effect": "allow"}])
        item = "item-p01"
        start = len(self.provider.requests)
        self._prompt(agent, session, "P01", item)
        history = self._await(agent, session, item)
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.assertEqual(self._request(agent, "permission.request.list")["result"], [])
        self.assertIn("PERM_DONE", json.dumps(history))
        self.assertEqual((self.project_root / args["path"]).read_text(), "written\n")
        self._capture("PERM01", agent, session, item, files, {"decision": "allow", "pending": [], "terminal": "completed"}, {"prompts": ["P01"]}, start)

        self._write({"cases/trusted.txt": "before\n"}, profile_label="perm01-trusted")
        self.provider.add("P01TRUST", "write", {"path": "cases/trusted.txt", "content": "trusted\n"}, "call-p01trust")
        trusted, _ = self._agent("perm01-trusted", policy="write", project_id="owned-perm01-trusted", config=False)
        trusted_session = "session-perm01-trusted"
        self.assertTrue(self._request(trusted, "session.create", sessionID=trusted_session).get("ok"))
        self.assertEqual(self._request(trusted, "permission.request.list")["result"], [])
        self.assertEqual(self._request(trusted, "session.permission.list", sessionID=trusted_session)["result"], [])
        self._prompt(trusted, trusted_session, "P01TRUST", "item-p01-trust")
        trusted_history = self._await(trusted, trusted_session, "item-p01-trust")
        self.assertEqual(trusted_history["lastExecution"]["status"], "completed")
        self.assertEqual((self.project_root / "cases/trusted.txt").read_text(), "trusted\n")
        self.assertEqual(self._request(trusted, "permission.request.list")["result"], [])
        case01 = next(case for case in self.manifest["cases"] if case.get("id") == "PERM01")
        case01.setdefault("publicInputs", {})["trustedExecution"] = {"projectID": "owned-perm01-trusted", "toolPolicy": "write", "toolCall": {"marker": "P01TRUST", "name": "write", "arguments": {"path": "cases/trusted.txt", "content": "trusted\n"}, "callID": "call-p01trust"}}
        self._save_manifest()
        forbidden_create = self._request(trusted, "session.create", sessionID="session-perm01-forbidden", permissions=[{"action": "edit", "resource": "cases/x.txt", "effect": "allow"}])
        self.assertFalse(forbidden_create.get("ok"), forbidden_create)
        self.assertEqual(forbidden_create["error"]["code"], "PERMISSION_DISABLED")
        absent = self._request(trusted, "session.history", sessionID="session-perm01-forbidden")
        self.assertFalse(absent.get("ok"), absent)
        self.assertEqual(absent["error"]["code"], "NOT_FOUND")
        for op, fields in (("session.permission.create", {"sessionID": trusted_session, "action": "edit", "resources": ["cases/x.txt"], "effect": "allow"}), ("session.permission.reply", {"sessionID": trusted_session, "requestID": "missing", "decision": "once"}), ("session.permission.get", {"sessionID": trusted_session, "requestID": "missing"}), ("permission.saved.list", {}), ("permission.saved.remove", {"savedID": "missing"})):
            disabled = self._request(trusted, op, **fields)
            self.assertFalse(disabled.get("ok"), disabled)
            self.assertEqual(disabled["error"]["code"], "PERMISSION_DISABLED")
        unsupported = self._unsupported_argv("perm01-unsupported")
        rejected = subprocess.run(unsupported, capture_output=True, text=True, timeout=70, check=False)
        self.operation_log.append({"profileLabel": "perm01-unsupported", "database": str(self.db_root / "perm01-unsupported.sqlite"), "startupProbeResult": {"returncode": rejected.returncode, "stdout": rejected.stdout, "stderr": rejected.stderr}})
        self._persist_controller_trace()
        self.assertEqual(rejected.returncode, 2)
        self.assertEqual(rejected.stdout, "")
        case01.setdefault("actual", {})["unsupportedPolicyStartup"] = {"returncode": rejected.returncode, "stdout": rejected.stdout, "stderr": rejected.stderr}
        self._save_manifest()

    def test_perm02_agent_allow_then_session_deny(self):
        files = {"cases/edit.txt": "old\n"}
        agent, session, _ = self._begin("perm02", files=files, policy="write", calls={"P02": ("write", {"path": "cases/edit.txt", "content": "new\n"}, "call-p02")}, rules=[{"action": "*", "resource": "*", "effect": "ask"}, {"action": "edit", "resource": "cases/edit.txt", "effect": "allow"}], session_rules=[{"action": "edit", "resources": ["cases/edit.txt"], "effect": "deny"}])
        item = "item-p02"
        start = len(self.provider.requests)
        self._prompt(agent, session, "P02", item)
        history = self._await(agent, session, item)
        self.assertEqual((self.project_root / "cases/edit.txt").read_text(), "old\n")
        self.assertEqual(self._request(agent, "permission.request.list")["result"], [])
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.assertIn("PERMISSION_DENIED", json.dumps(history))
        self._capture("PERM02", agent, session, item, files, {"bytes": {"cases/edit.txt": "old\n"}, "pending": [], "classification": "PERMISSION_DENIED"}, {"prompts": ["P02"], "sessionRules": [{"action": "edit", "resources": ["cases/edit.txt"], "effect": "deny"}]}, start)

    def test_perm03_session_allow_overrides_configured_deny(self):
        files = {"cases/edit.txt": "old\n"}
        agent, session, _ = self._begin("perm03", files=files, policy="write", calls={"P03": ("write", {"path": "cases/edit.txt", "content": "new\n"}, "call-p03")}, rules=[{"action": "*", "resource": "*", "effect": "ask"}, {"action": "edit", "resource": "cases/edit.txt", "effect": "deny"}], session_rules=[{"action": "edit", "resources": ["cases/edit.txt"], "effect": "allow"}])
        item = "item-p03"
        start = len(self.provider.requests)
        self._prompt(agent, session, "P03", item)
        history = self._await(agent, session, item)
        self.assertEqual((self.project_root / "cases/edit.txt").read_text(), "new\n")
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.assertEqual(self._request(agent, "permission.request.list")["result"], [])
        self._capture("PERM03", agent, session, item, files, {"bytes": {"cases/edit.txt": "new\n"}, "terminal": "completed"}, {"prompts": ["P03"]}, start)

    def test_perm04_once_is_not_saved_and_read_asks_again(self):
        files = {"cases/read.txt": "secretless fixture\n"}
        agent, session, project_id = self._begin("perm04", files=files, policy="read", calls={"P04A": ("read", {"path": "cases/read.txt"}, "call-p04a"), "P04B": ("read", {"path": "cases/read.txt"}, "call-p04b")})
        start = len(self.provider.requests)
        operations = []
        for marker in ("P04A", "P04B"):
            item = "item-" + marker.lower()
            self._prompt(agent, session, marker, item)
            pending = self._pending(agent, session)[0]
            operations.append({"prompt": marker, "request": pending})
            if marker == "P04A":
                reply = self._reply(agent, session, pending, "once")
                operations.append({"reply": reply})
                history = self._await(agent, session, item)
                self.assertEqual(history["lastExecution"]["status"], "completed")
            else:
                self.assertEqual(self._request(agent, "permission.saved.list", projectID=project_id)["result"], [])
                reply = self._reply(agent, session, pending, "once")
                operations.append({"reply": reply})
                self._await(agent, session, item)
        self._capture("PERM04", agent, session, "item-p04b", files, {"asks": 2, "saved": [], "decisions": ["once", "once"]}, {"steps": operations}, start)

    def test_perm05_plain_reject_aborts_without_mutation(self):
        files = {"cases/write.txt": "old\n"}
        agent, session, _ = self._begin("perm05", files=files, policy="write", calls={"P05": ("write", {"path": "cases/write.txt", "content": "new\n"}, "call-p05")})
        item = "item-p05"
        start = len(self.provider.requests)
        self._prompt(agent, session, "P05", item)
        pending = self._pending(agent, session)[0]
        reply = self._reply(agent, session, pending, "reject")
        history = self._await(agent, session, item)
        self.assertTrue(reply.get("ok"), reply)
        self.assertEqual(history["lastExecution"]["status"], "interrupted")
        self.assertEqual(self._request(agent, "session.permission.list", sessionID=session)["result"], [])
        self.assertEqual((self.project_root / "cases/write.txt").read_text(), "old\n")
        self.assertEqual(len(self.provider.requests[start:]), 1)
        self.assertNotIn("PERM_DONE", json.dumps(history))
        rejected_window = next(value for value in self.prompt_windows if value["marker"] == "P05")
        self.assertFalse(any(event.get("frame", {}).get("event") == "tool.completed" and event.get("frame", {}).get("callID") == "call-p05" for event in agent.events[rejected_window["eventStart"]:]))
        self._prompt(agent, session, "P05NEXT", "item-p05-next")
        next_history = self._await(agent, session, "item-p05-next")
        self.assertEqual(next_history["lastExecution"]["status"], "completed")
        next_window = next(request for request in self.provider.requests[self.prompt_baselines[(session, "item-p05-next")]["providerStart"]:] if _latest_user_marker(request) == "P05NEXT")
        aborted_results = [message for message in next_window.get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == "call-p05"]
        self.assertEqual(len(aborted_results), 1)
        self.assertEqual(aborted_results[0].get("content"), EXPECTED_ABORTED_TOOL_CONTENT)
        durable_aborted = [message for message in history.get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == "call-p05"]
        self.assertLessEqual(len(durable_aborted), 1)
        if durable_aborted:
            self.assertEqual(durable_aborted[0].get("content"), EXPECTED_ABORTED_TOOL_CONTENT)
        self._capture("PERM05", agent, session, item, files, {"bytes": {"cases/write.txt": "old\n"}, "terminal": "interrupted", "ordinaryContinuation": False}, {"prompt": "P05", "reply": reply, "nextTerminal": next_history["lastExecution"]}, start)

    def test_perm06_reject_feedback_is_recoverable_wrapped_error(self):
        files = {"cases/write.txt": "old\n"}
        agent, session, project_id = self._begin("perm06", files=files, policy="write", calls={"P06": ("write", {"path": "cases/write.txt", "content": "new\n"}, "call-p06")})
        item = "item-p06"
        start = len(self.provider.requests)
        self._prompt(agent, session, "P06", item)
        pending = self._pending(agent, session)[0]
        self._reply(agent, session, pending, "reject", "please leave the file unchanged")
        history = self._await(agent, session, item)
        self.assertEqual(history["lastExecution"]["status"], "completed")
        encoded = json.dumps(history)
        self.assertIn("PERMISSION_CORRECTED", encoded)
        self.assertIn("Unable to write cases/write.txt", encoded)
        self.assertEqual((self.project_root / "cases/write.txt").read_text(), "old\n")
        self._prompt(agent, session, "P06NEXT", "item-p06-next")
        next_history = self._await(agent, session, "item-p06-next")
        self.assertEqual(next_history["lastExecution"]["status"], "completed")
        next_window = next(request for request in self.provider.requests[self.prompt_baselines[(session, "item-p06-next")]["providerStart"]:] if _latest_user_marker(request) == "P06NEXT")
        followup_tools = [message for message in next_window.get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == "call-p06"]
        self.assertEqual(len(followup_tools), 1)
        self.assertEqual(followup_tools[0].get("content"), EXPECTED_TOOL_ERROR_CONTENT["P06"])
        durable_tools = [message for message in next_history.get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == "call-p06"]
        self.assertEqual(len(durable_tools), 1)
        self.assertEqual(durable_tools[0].get("content"), EXPECTED_TOOL_ERROR_CONTENT["P06"])
        self.assertEqual((self.project_root / "cases/write.txt").read_text(), "old\n")
        self.assertEqual(self._request(agent, "permission.request.list")["result"], [])
        self.assertEqual(self._request(agent, "permission.saved.list", projectID=project_id)["result"], [])
        self._capture("PERM06", agent, session, item, files, {"bytes": {"cases/write.txt": "old\n"}, "classification": "PERMISSION_CORRECTED", "terminal": "completed"}, {"prompt": "P06", "feedback": "please leave the file unchanged", "followupPrompt": "P06NEXT", "followupTerminal": next_history["lastExecution"], "followupToolCallID": "call-p06", "followupToolContent": followup_tools[0]["content"], "pendingAfterFollowup": [], "savedAfterFollowup": []}, start)

    def test_perm07_always_releases_waiters_saves_and_stale_reply_fails(self):
        files = {"edit/a.txt": "a0\n", "edit/b.txt": "b0\n", "edit/c.txt": "c0\n"}
        self._write(files)
        self.provider.add("P07A", "write", {"path": "edit/a.txt", "content": "a1\n"}, "call-p07a")
        self.provider.add("P07B", "write", {"path": "edit/b.txt", "content": "b1\n"}, "call-p07b")
        self.provider.add("P07C", "write", {"path": "edit/c.txt", "content": "c1\n"}, "call-p07c")
        project_id = "owned-perm07"
        self._upsert_case({"id": "PERM07", "rootOwned": False, "resetRecipe": {"root": str(self.project_root), "files": files}, "expected": EXPECTED["PERM07"], "publicInputs": {"projectID": project_id, "toolPolicy": "write", "agentRules": [{"action": "*", "resource": "*", "effect": "ask"}], "toolCalls": [{"marker": "P07A", "name": "write", "arguments": {"path": "edit/a.txt", "content": "a1\n"}, "callID": "call-p07a"}, {"marker": "P07B", "name": "write", "arguments": {"path": "edit/b.txt", "content": "b1\n"}, "callID": "call-p07b"}, {"marker": "P07C", "name": "write", "arguments": {"path": "edit/c.txt", "content": "c1\n"}, "callID": "call-p07c"}]}, "operations": {"plannedPrompts": ["P07A", "P07B", "P07C"], "plannedAlways": {"requestSave": ["*"]}}})
        a, _ = self._agent("perm07", policy="write", project_id=project_id, rules=[{"action": "*", "resource": "*", "effect": "ask"}])
        session_a, session_b = "session-perm07a", "session-perm07b"
        for session in (session_a, session_b):
            self.assertTrue(self._request(a, "session.create", sessionID=session).get("ok"))
        start = len(self.provider.requests)
        self._prompt(a, session_a, "P07A", "item-p07a")
        self._prompt(a, session_b, "P07B", "item-p07b")
        pending_a = self._pending(a, session_a)[0]
        pending_b = self._pending(a, session_b)[0]
        self.assertEqual(pending_a["save"], ["*"])
        reply = self._reply(a, session_a, pending_a, "always")
        self.assertTrue(reply.get("ok"), reply)
        self._await(a, session_a, "item-p07a")
        self._await(a, session_b, "item-p07b")
        self.assertEqual(self._request(a, "permission.request.list")["result"], [])
        stale = self._reply(a, session_b, pending_b, "once")
        self.assertFalse(stale.get("ok"))
        self.assertEqual(stale["error"]["code"], "PERMISSION_NOT_FOUND")
        saved = self._request(a, "permission.saved.list", projectID=project_id)["result"]
        self.assertEqual([(row["action"], row["resource"]) for row in saved], [("edit", "*")])
        session_c = "session-perm07c"
        self.assertTrue(self._request(a, "session.create", sessionID=session_c).get("ok"))
        prompt_start = len(a.events)
        self._prompt(a, session_c, "P07C", "item-p07c")
        third_history = self._await(a, session_c, "item-p07c")
        self.assertEqual(third_history["lastExecution"]["status"], "completed")
        self.assertEqual((self.project_root / "edit/c.txt").read_text(), "c1\n")
        self.assertEqual(self._request(a, "permission.request.list")["result"], [])
        self.assertFalse(any(event.get("frame", {}).get("sessionID") == session_c and event.get("frame", {}).get("event") == "permission.asked" for event in a.events[prompt_start:]))
        self._capture("PERM07", a, session_a, "item-p07a", files, EXPECTED["PERM07"], {"promptSessions": [session_a, session_b], "always": "decision derives saved patterns from pending request", "staleReply": "once"}, start)

    def test_perm08_saved_grant_cannot_override_configured_deny(self):
        files = {"edit/seed.txt": "seed0\n", "edit/locked.txt": "old\n"}
        rules = [{"action": "*", "resource": "*", "effect": "ask"}, {"action": "edit", "resource": "edit/locked.txt", "effect": "deny"}]
        agent, session, project_id = self._begin("perm08", files=files, policy="write", calls={"P08SEED": ("write", {"path": "edit/seed.txt", "content": "seed1\n"}, "call-p08seed"), "P08": ("write", {"path": "edit/locked.txt", "content": "new\n"}, "call-p08")}, rules=rules)
        start = len(self.provider.requests)
        item_seed = "item-p08-seed"
        self._prompt(agent, session, "P08SEED", item_seed)
        seed_request = self._pending(agent, session)[0]
        self.assertEqual(seed_request["save"], ["*"])
        self._reply(agent, session, seed_request, "always")
        self._await(agent, session, item_seed)
        self.assertEqual(self._request(agent, "permission.saved.list", projectID=project_id)["result"][0]["resource"], "*")
        item = "item-p08"
        self._prompt(agent, session, "P08", item)
        history = self._await(agent, session, item)
        self.assertEqual((self.project_root / "edit/locked.txt").read_text(), "old\n")
        self.assertEqual(self._request(agent, "permission.request.list")["result"], [])
        self.assertIn("PERMISSION_DENIED", json.dumps(history))
        self._capture("PERM08", agent, session, item, files, EXPECTED["PERM08"], {"seedGrant": {"decision": "always", "requestSave": ["*"]}, "prompt": "P08"}, start)

    def test_perm09_remove_saved_and_nonexistent_is_idempotent(self):
        files = {"edit/remove.txt": "old\n"}
        agent, session, project_id = self._begin("perm09", files=files, policy="write", calls={"P09A": ("write", {"path": "edit/remove.txt", "content": "one\n"}, "call-p09a"), "P09B": ("write", {"path": "edit/remove.txt", "content": "two\n"}, "call-p09b")})
        start = len(self.provider.requests)
        self._prompt(agent, session, "P09A", "item-p09a")
        pending = self._pending(agent, session)[0]
        self.assertEqual(pending["save"], ["*"])
        self._reply(agent, session, pending, "always")
        self._await(agent, session, "item-p09a")
        saved = self._request(agent, "permission.saved.list", projectID=project_id)["result"]
        self.assertEqual(len(saved), 1)
        removed = self._request(agent, "permission.saved.remove", savedID=saved[0]["id"])
        missing = self._request(agent, "permission.saved.remove", savedID="nonexistent-saved-id")
        self.assertTrue(removed.get("ok") and missing.get("ok"))
        self._write({"edit/remove.txt": "old\n"})
        self._prompt(agent, session, "P09B", "item-p09b")
        pending_again = self._pending(agent, session)[0]
        self.assertEqual(pending_again["action"], "edit")
        self._reply(agent, session, pending_again, "once")
        self._await(agent, session, "item-p09b")
        self.assertEqual(self._request(agent, "permission.saved.list", projectID=project_id)["result"], [])
        self._capture("PERM09", agent, session, "item-p09b", files, {"asks": 2, "savedAfter": [], "removeMissing": "success"}, {"always": {"requestSave": ["*"]}, "remove": saved[0]["id"], "removeMissing": "nonexistent-saved-id", "secondDecision": "once"}, start)

    def test_perm10_saved_namespace_and_session_rules_survive_idle_restart(self):
        files = {"edit/restart.txt": "old\n", "session-only/session.txt": "session0\n"}
        self._write(files, profile_label="perm10-before", database=self.db_root / "restart.sqlite")
        project_id = "owned-perm10-a"
        rules = [{"action": "*", "resource": "*", "effect": "ask"}, {"action": "edit", "resource": "session-only/session.txt", "effect": "deny"}]
        db = self.db_root / "restart.sqlite"
        self._upsert_case({"id": "PERM10", "rootOwned": False, "resetRecipe": {"root": str(self.project_root), "files": files}, "expected": EXPECTED["PERM10"], "publicInputs": {"projectID": project_id, "toolPolicy": "write", "agentRules": rules, "sessionRules": [{"action": "edit", "resource": "session-only/session.txt", "effect": "allow"}], "database": str(db), "toolCalls": [{"marker": "P10SAVE", "name": "write", "arguments": {"path": "edit/restart.txt", "content": "saved\n"}, "callID": "call-p10save"}, {"marker": "P10SESSION", "name": "write", "arguments": {"path": "session-only/session.txt", "content": "session\n"}, "callID": "call-p10session"}, {"marker": "P10OTHER", "name": "write", "arguments": {"path": "edit/restart.txt", "content": "other\n"}, "callID": "call-p10other"}]}, "operations": {"restartRequired": True, "namespaceIsolation": "same-database"}})
        agent, _ = self._agent("perm10-before", policy="write", project_id=project_id, rules=rules, db=db)
        session = "session-perm10"
        start = len(self.provider.requests)
        self.assertTrue(self._request(agent, "session.create", sessionID=session, permissions=[{"action": "edit", "resource": "session-only/session.txt", "effect": "allow"}]).get("ok"))
        self.provider.add("P10SAVE", "write", {"path": "edit/restart.txt", "content": "saved\n"}, "call-p10save")
        self._prompt(agent, session, "P10SAVE", "item-p10save")
        request = self._pending(agent, session)[0]
        self.assertEqual(request["save"], ["*"])
        self._reply(agent, session, request, "always")
        self._await(agent, session, "item-p10save")
        closed = self._close_agent(agent)
        self.cleanup_outcomes.append(closed)
        self.agents.remove(agent)
        self.assertTrue(_natural_close(closed), closed)
        self.operation_log.append({"profileLabel": "perm10-after", "database": str(db), "restart": {"fromProfile": "perm10-before", "projectID": project_id}})
        self._persist_controller_trace()
        restarted, _ = self._agent("perm10-after", policy="write", project_id=project_id, rules=rules, db=db)
        saved = self._request(restarted, "permission.saved.list", projectID=project_id)["result"]
        self.assertEqual([(x["action"], x["resource"]) for x in saved], [("edit", "*")])
        self.provider.add("P10SESSION", "write", {"path": "session-only/session.txt", "content": "session\n"}, "call-p10session")
        self._prompt(restarted, session, "P10SESSION", "item-p10session")
        self._await(restarted, session, "item-p10session")
        self.assertEqual((self.project_root / "session-only/session.txt").read_text(), "session\n")
        self._capture("PERM10", restarted, session, "item-p10session", files, EXPECTED["PERM10"], {"restartDatabase": str(db), "sessionRule": {"action": "edit", "resource": "session-only/session.txt", "effect": "allow"}}, start)
        closed = self._close_agent(restarted)
        self.cleanup_outcomes.append(closed)
        self.agents.remove(restarted)
        self.assertTrue(_natural_close(closed), closed)
        other_project = "owned-perm10-b"
        self.operation_log.append({"profileLabel": "perm10-other", "database": str(db), "restart": {"fromProfile": "perm10-after", "projectID": other_project}})
        self._persist_controller_trace()
        other, _ = self._agent("perm10-other", policy="write", project_id=other_project, rules=rules, db=db)
        other_session = "session-perm10-other"
        self.assertTrue(self._request(other, "session.create", sessionID=other_session).get("ok"))
        saved_a = self._request(other, "permission.saved.list", projectID=project_id)["result"]
        saved_b = self._request(other, "permission.saved.list", projectID=other_project)["result"]
        self.assertEqual([(x["action"], x["resource"]) for x in saved_a], [("edit", "*")])
        self.assertEqual(saved_b, [])
        self.provider.add("P10OTHER", "write", {"path": "edit/restart.txt", "content": "other\n"}, "call-p10other")
        self._prompt(other, other_session, "P10OTHER", "item-p10other")
        pending = self._pending(other, other_session)[0]
        self.assertEqual(pending["action"], "edit")
        self.assertTrue(any(resource.endswith("edit/restart.txt") for resource in pending["resources"]))
        self.assertEqual((self.project_root / "edit/restart.txt").read_text(), "saved\n")
        self._reply(other, other_session, pending, "reject")
        self._await(other, other_session, "item-p10other")
        self.assertEqual(self._request(other, "permission.saved.list", projectID=other_project)["result"], [])
        case10 = next(case for case in self.manifest["cases"] if case.get("id") == "PERM10")
        case10["actual"]["namespaceB"] = {"projectID": other_project, "savedA": saved_a, "savedB": saved_b, "pendingB": pending, "tree": _tree(self.project_root), "historyB": self._history(other, other_session)}
        case10["operations"]["sameDatabaseRestart"] = {"database": str(db), "profileA": project_id, "profileB": other_project}
        self._save_manifest()

    def test_perm11_interrupt_waiting_read_clears_pending_and_allows_fresh_request(self):
        files = {"cases/read.txt": "fresh fixture\n"}
        agent, session, project_id = self._begin("perm11", files=files, policy="read", calls={"P11A": ("read", {"path": "cases/read.txt"}, "call-p11a"), "P11B": ("read", {"path": "cases/read.txt"}, "call-p11b")})
        start = len(self.provider.requests)
        self._prompt(agent, session, "P11A", "item-p11a")
        pending = self._pending(agent, session)[0]
        interrupted_window = next(value for value in self.prompt_windows if value["marker"] == "P11A")
        interrupted = self._request(agent, "session.interrupt", sessionID=session, awaitSettlement=True)
        self.assertTrue(interrupted.get("ok"), interrupted)
        self.assertTrue(interrupted["result"]["interrupted"])
        history = self._await(agent, session, "item-p11a")
        self.assertEqual(history["lastExecution"]["status"], "interrupted")
        self.assertNotIn("fresh fixture", json.dumps(history))
        self.assertEqual(self._request(agent, "session.permission.list", sessionID=session)["result"], [])
        stale = self._reply(agent, session, pending, "once")
        self.assertFalse(stale.get("ok"))
        self.assertEqual(stale["error"]["code"], "PERMISSION_NOT_FOUND")
        self.assertEqual(len(self.provider.requests[start:]), 1)
        self.assertFalse(any(event.get("frame", {}).get("event") == "tool.completed" and event.get("frame", {}).get("callID") == "call-p11a" for event in agent.events[interrupted_window["eventStart"]:]))
        self._prompt(agent, session, "P11B", "item-p11b")
        pending2 = self._pending(agent, session)[0]
        self.assertEqual(pending2["action"], "read")
        p11b_start = self.prompt_baselines[(session, "item-p11b")]["providerStart"]
        p11b_requests = [request for request in self.provider.requests[p11b_start:] if _latest_user_marker(request) == "P11B"]
        self.assertEqual(len(p11b_requests), 1)
        self.assertNotIn("fresh fixture", json.dumps(p11b_requests[0]))
        prior_tool = [message for message in p11b_requests[0].get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == "call-p11a"]
        self.assertEqual(len(prior_tool), 1)
        self.assertEqual(prior_tool[0].get("content"), EXPECTED_INTERRUPTED_TOOL_CONTENT)
        durable_interrupted = [message for message in history.get("messages", []) if message.get("role") == "tool" and message.get("tool_call_id") == "call-p11a"]
        self.assertEqual(len(durable_interrupted), 1)
        self.assertEqual(durable_interrupted[0].get("content"), EXPECTED_INTERRUPTED_TOOL_CONTENT)
        self._reply(agent, session, pending2, "once")
        next_history = self._await(agent, session, "item-p11b")
        self.assertEqual(next_history["lastExecution"]["status"], "completed")
        self.assertEqual((self.project_root / "cases/read.txt").read_text(), "fresh fixture\n")
        self.assertEqual(self._request(agent, "permission.request.list")["result"], [])
        self.assertEqual(self._request(agent, "permission.saved.list", projectID=project_id)["result"], [])
        self._capture("PERM11", agent, session, "item-p11b", files, {"pendingAfterInterrupt": [], "staleReply": "PERMISSION_NOT_FOUND", "freshRequest": True, "bytes": {"cases/read.txt": "fresh fixture\n"}, "saved": [], "priorToolContent": EXPECTED_INTERRUPTED_TOOL_CONTENT}, {"interrupt": {"awaitSettlement": True}, "staleReply": "once", "freshDecision": "once", "priorCallID": "call-p11a", "priorToolContent": EXPECTED_INTERRUPTED_TOOL_CONTENT}, start)

    def test_perm12_close_while_write_waits_joins_without_mutation(self):
        files = {"cases/close.txt": "old\n"}
        self._write(files)
        self.provider.add("P12", "write", {"path": "cases/close.txt", "content": "late\n"}, "call-p12")
        self._upsert_case({"id": "PERM12", "rootOwned": False, "resetRecipe": {"root": str(self.project_root), "files": files}, "expected": EXPECTED["PERM12"], "publicInputs": {"toolPolicy": "write", "toolCalls": [{"marker": "P12", "name": "write", "arguments": {"path": "cases/close.txt", "content": "late\n"}, "callID": "call-p12"}]}, "operations": {"plannedPrompt": "P12", "plannedCloseWhilePending": True}})
        agent, project_id = self._agent("perm12", policy="write")
        session = "session-perm12"
        self.assertTrue(self._request(agent, "session.create", sessionID=session).get("ok"))
        start = len(self.provider.requests)
        self._prompt(agent, session, "P12", "item-p12")
        self._pending(agent, session)
        outcome = self._close_agent(agent)
        self.cleanup_outcomes.append(outcome)
        self.agents.remove(agent)
        self.assertTrue(_natural_close(outcome), outcome)
        self.assertEqual((self.project_root / "cases/close.txt").read_text(), "old\n")
        self._capture_raw("PERM12", agent, session, "item-p12", files, {"bytes": {"cases/close.txt": "old\n"}, "pendingIsEphemeral": True}, {"prompt": "P12", "close": outcome}, start)

    def test_perm13_two_target_patch_is_one_atomic_permission_request(self):
        files = {"cases/a.txt": "old a\n", "cases/b.txt": "old b\n"}
        patch = "*** Begin Patch\n*** Update File: cases/a.txt\n@@\n-old a\n+new a\n*** Update File: cases/b.txt\n@@\n-old b\n+new b\n*** End Patch"
        agent, session, _ = self._begin("perm13", files=files, policy="patch", model="gpt-native-patch", calls={"P13": ("patch", {"patchText": patch}, "call-p13")})
        item = "item-p13"
        start = len(self.provider.requests)
        self._prompt(agent, session, "P13", item)
        pending = self._pending(agent, session)[0]
        self.assertEqual(len(pending["resources"]), 2)
        self.assertEqual((self.project_root / "cases/a.txt").read_text(), "old a\n")
        self.assertEqual((self.project_root / "cases/b.txt").read_text(), "old b\n")
        self._reply(agent, session, pending, "once")
        history = self._await(agent, session, item)
        self.assertEqual((self.project_root / "cases/a.txt").read_text(), "new a\n")
        self.assertEqual((self.project_root / "cases/b.txt").read_text(), "new b\n")
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self._capture("PERM13", agent, session, item, files, {"bytes": {"cases/a.txt": "new a\n", "cases/b.txt": "new b\n"}, "asks": 1}, {"tool": "patch", "literalPatch": patch, "decision": "once"}, start)

    def test_perm14_invalid_patch_context_fails_before_request(self):
        files = {"cases/a.txt": "actual\n"}
        invalid = "*** Begin Patch\n*** Update File: cases/a.txt\n@@\n-missing\n+new\n*** End Patch"
        agent, session, _ = self._begin("perm14", files=files, policy="patch", model="gpt-native-patch", calls={"P14": ("patch", {"patchText": invalid}, "call-p14")})
        item = "item-p14"
        start = len(self.provider.requests)
        self._prompt(agent, session, "P14", item)
        history = self._await(agent, session, item)
        self.assertEqual(self._request(agent, "permission.request.list")["result"], [])
        self.assertEqual((self.project_root / "cases/a.txt").read_text(), "actual\n")
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.assertEqual(len(self.provider.requests[start:]), 2)
        self.assertIn("PREPARATION_FAILED", json.dumps(history))
        self.assertNotIn("PERMISSION_DENIED", json.dumps(history))
        window = next(value for value in self.prompt_windows if value["marker"] == "P14")
        asked = [event.get("frame", {}) for event in agent.events[window["eventStart"]:] if event.get("frame", {}).get("event") == "permission.asked"]
        self.assertFalse(any((event.get("request", event).get("sessionID") or event.get("sessionID")) == session and ((event.get("request", event).get("source") or {}).get("id") in {None, "call-p14"}) for event in asked))
        self._capture("PERM14", agent, session, item, files, {"pending": [], "bytes": {"cases/a.txt": "actual\n"}, "preparationFailure": True}, {"literalPatch": invalid}, start)

    def test_perm15_reject_cascades_same_session_only(self):
        files = {"cases/a.txt": "a0\n", "cases/b.txt": "b0\n", "cases/c.txt": "c0\n"}
        self._write(files)
        for marker, path, content in (("P15A", "cases/a.txt", "a1\n"), ("P15C", "cases/c.txt", "c1\n")):
            self.provider.add(marker, "write", {"path": path, "content": content}, "call-" + marker.lower())
        self._upsert_case({"id": "PERM15", "rootOwned": False, "resetRecipe": {"root": str(self.project_root), "files": files}, "expected": EXPECTED["PERM15"], "publicInputs": {"toolPolicy": "write", "toolCalls": [{"marker": marker, "name": "write", "arguments": {"path": path, "content": content}, "callID": "call-" + marker.lower()} for marker, path, content in (("P15A", "cases/a.txt", "a1\n"), ("P15C", "cases/c.txt", "c1\n"))]}, "operations": {"plannedPrompts": ["P15A", "P15C"], "plannedPermissionCreate": {"sessionID": "session-perm15a", "action": "edit", "resources": ["cases/b.txt"]}}})
        agent, _ = self._agent("perm15", policy="write")
        s1, s2 = "session-perm15a", "session-perm15b"
        for session in (s1, s2):
            self.assertTrue(self._request(agent, "session.create", sessionID=session).get("ok"))
        start = len(self.provider.requests)
        self._prompt(agent, s1, "P15A", "item-p15a")
        first = self._pending(agent, s1)[0]
        extra = self._request(agent, "session.permission.create", sessionID=s1, action="edit", resources=["cases/b.txt"])
        self.assertTrue(extra.get("ok"), extra)
        self._prompt(agent, s2, "P15C", "item-p15c")
        other = self._pending(agent, s2)[0]
        rejected = self._reply(agent, s1, first, "reject")
        self.assertTrue(rejected.get("ok"), rejected)
        self._await(agent, s1, "item-p15a")
        self.assertEqual(self._request(agent, "session.permission.list", sessionID=s1)["result"], [])
        still_pending = self._request(agent, "session.permission.list", sessionID=s2)["result"]
        self.assertEqual([x["id"] for x in still_pending], [other["id"]])
        self._reply(agent, s2, other, "once")
        self._await(agent, s2, "item-p15c")
        self._capture("PERM15", agent, s1, "item-p15a", files, EXPECTED["PERM15"], {"createRequest": {"sessionID": s1, "action": "edit", "resources": ["cases/b.txt"]}, "reject": "first", "otherDecision": "once"}, start)

    def test_perm17_edit_no_match_still_asks_before_mutation(self):
        files = {"cases/edit.txt": "old\nkeep\n"}
        agent, session, project_id = self._begin("perm17", files=files, policy="write", calls={"P17A": ("edit", {"path": "cases/edit.txt", "oldString": "old", "newString": "new"}, "call-p17a"), "P17B": ("edit", {"path": "cases/edit.txt", "oldString": "absent", "newString": "unused"}, "call-p17b")})
        start = len(self.provider.requests)
        item_a = "item-p17a"
        self._prompt(agent, session, "P17A", item_a)
        first = self._pending(agent, session)[0]
        self.assertEqual((self.project_root / "cases/edit.txt").read_text(), "old\nkeep\n")
        self._reply(agent, session, first, "once")
        history_a = self._await(agent, session, item_a)
        self.assertEqual(history_a["lastExecution"]["status"], "completed")
        self.assertEqual((self.project_root / "cases/edit.txt").read_text(), "new\nkeep\n")
        item_b = "item-p17b"
        self._prompt(agent, session, "P17B", item_b)
        second = self._pending(agent, session)[0]
        self.assertEqual(second["action"], "edit")
        self.assertEqual((self.project_root / "cases/edit.txt").read_text(), "new\nkeep\n")
        self._reply(agent, session, second, "once")
        history_b = self._await(agent, session, item_b)
        self.assertEqual(history_b["lastExecution"]["status"], "completed")
        self.assertIn("NO_MATCH", json.dumps(history_b))
        self.assertEqual((self.project_root / "cases/edit.txt").read_text(), "new\nkeep\n")
        self.assertEqual(self._request(agent, "permission.saved.list", projectID=project_id)["result"], [])
        self._capture("PERM17", agent, session, item_b, files, {"asks": 2, "afterFirst": "new\nkeep\n", "afterNoMatch": "new\nkeep\n", "terminal": "completed", "saved": []}, {"firstEdit": {"path": "cases/edit.txt", "oldString": "old", "newString": "new"}, "secondEdit": {"path": "cases/edit.txt", "oldString": "absent", "newString": "unused"}, "decisions": ["once", "once"]}, start)

    def _capture_raw(self, case_id, agent, session, item, initial, expected, operations, start_frame):
        operations = operations if isinstance(operations, dict) else {"steps": operations}
        case = {"id": case_id, "rootOwned": False, "resetRecipe": {"root": str(self.project_root), "files": initial}, "expected": expected, "operations": operations,
                "actual": {"tree": _tree(self.project_root), "operations": list(self.operation_log), "events": list(agent.events), "frames": list(agent.frames), "providerWindow": self.provider.requests[start_frame:], "cleanup": self.cleanup_outcomes, "captures": {"stdout": str(agent.output), "stderr": str(agent.error_output)}}}
        self.manifest["resources"].append({"root": str(self.project_root), "tree": _tree(self.project_root)})
        self._upsert_case(case)


def _natural_close(result):
    return bool(result and result.get("reply", {}).get("ok") and result.get("exit") == 0 and result.get("elapsed", 999) <= 10 and result.get("fallback") is None and not result.get("errors") and result.get("reaped") and result.get("readerStopped") and result.get("stdinClosed") and result.get("stdoutClosed"))


if __name__ == "__main__":
    unittest.main()
