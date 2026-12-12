"""Public-contract integration harness for M4.07.c2.

The coordinator runs the application and original-side comparisons. This file
uses only the documented JSONL Agent API and the supplied public corpus.
"""

from __future__ import annotations

import hashlib
import http.server
import importlib.util
import json
import os
import pathlib
import socketserver
import tempfile
import threading
import time
import unittest
from typing import Any


HERE = pathlib.Path(__file__).resolve().parent
WORKTREE = HERE.parents[3]
SPECS = WORKTREE / "specs"
CORPUS_PATH = SPECS / "rust-native-shell-permission-public-corpus.json"
AGENT_PATH = WORKTREE / "rust/e2e/tests/native-search/test_search.py"
REQUIREMENTS = ("SHELLPERM01", "SHELLPERM02", "SHELLPERM03", "SHELLPERM04", "SHELLPERM05", "SHELLPERM06")
READY_SECONDS = 70
SESSION_SECONDS = 15
PERMISSION_SECONDS = 2
SETTLEMENT_SECONDS = 15
CLOSE_SECONDS = 10


def load_agent_type():
    spec = importlib.util.spec_from_file_location("approved_jsonl_agent", AGENT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved Agent API could not be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


def snapshot_tree(root: pathlib.Path) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            result[rel] = {"type": "symlink", "target": os.readlink(path)}
        elif path.is_file():
            data = path.read_bytes()
            result[rel] = {
                "type": "file",
                "hex": data.hex(),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        elif path.is_dir():
            result[rel] = {"type": "directory"}
    return result


class ProviderHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(size))
        provider = self.server.provider  # type: ignore[attr-defined]
        response = provider.respond(request)
        encoded = response.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(encoded)
        self.wfile.flush()

    def log_message(self, _format, *args):
        return


class LocalProvider:
    """Deterministic local SSE provider driven by the supplied case manifest."""

    def __init__(self, model: str, cases: list[dict[str, Any]]):
        self.model = model
        self.cases = {case["callID"]: case for case in cases}
        self.lock = threading.Lock()
        self.requests: list[dict[str, Any]] = []
        self.responses: list[dict[str, Any]] = []
        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), ProviderHandler)
        self.server.daemon_threads = True
        self.server.provider = self  # type: ignore[attr-defined]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def start(self):
        self.thread.start()

    def respond(self, request: dict[str, Any]) -> str:
        messages = request.get("messages", [])
        newest_user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
        with self.lock:
            self.requests.append({"request": request, "newest_user": newest_user, "at": time.time()})
        call_case = next((case for marker, case in self.cases.items() if marker in str(newest_user)), None)
        tool_message = next((m for m in reversed(messages) if m.get("role") == "tool"), None)
        if call_case is None:
            answer = {"role": "assistant", "content": "NEXT_DONE"}
            body = [self._chunk({"role": "assistant", "content": answer["content"]}), self._finish("stop")]
        elif tool_message is not None and tool_message.get("tool_call_id") == call_case["callID"]:
            answer = {"role": "assistant", "content": "SHELL_DONE"}
            body = [self._chunk({"role": "assistant", "content": answer["content"]}), self._finish("stop")]
        else:
            answer = {"role": "assistant", "tool_call": call_case["callID"]}
            body = [
                self._chunk({"role": "assistant", "tool_calls": [{
                    "index": 0,
                    "id": call_case["callID"],
                    "type": "function",
                    "function": {"name": "shell", "arguments": json.dumps(call_case["arguments"], separators=(",", ":"))},
                }]}),
                self._finish("tool_calls"),
            ]
        response = "".join(f"data: {json.dumps(item, separators=(',', ':'))}\n\n" for item in body)
        response += "data: [DONE]\n\n"
        with self.lock:
            self.responses.append({"answer": answer, "case": call_case and call_case["case"],
                                  "newest_user": newest_user, "at": time.time()})
        return response

    def _chunk(self, delta: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": "fixture",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": self.model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
        }

    def _finish(self, reason: str) -> dict[str, Any]:
        return {
            "id": "fixture",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": self.model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": reason}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }

    def close(self) -> dict[str, Any]:
        started = time.monotonic()
        errors = []
        if self.thread.is_alive():
            try:
                self.server.shutdown()
            except Exception as exc:  # recorded cleanup outcome
                errors.append(f"shutdown:{type(exc).__name__}")
        try:
            self.server.server_close()
        except Exception as exc:
            errors.append(f"socket:{type(exc).__name__}")
        if self.thread.ident is not None:
            self.thread.join(CLOSE_SECONDS)
        return {"elapsed": time.monotonic() - started, "threadStopped": not self.thread.is_alive(), "errors": errors}


class ShellPermissionContract(unittest.TestCase):
    """End-to-end public Agent/provider contract against Root-owned fixtures."""

    def test_corpus_and_runtime(self):
        corpus = json.loads(CORPUS_PATH.read_text())
        self.assertEqual(tuple(corpus["requirements"]), REQUIREMENTS)
        self.assertEqual(corpus["counts"], {"tool_calls": 20, "paired_original": 18, "native_only_guards": 2})
        literal_cases = json.loads(json.dumps(corpus["cases"]))
        cases = json.loads(json.dumps(literal_cases))
        self.assertEqual([case["case"] for case in cases], list(range(1, 21)))

        env_names = {
            "rust": "ROOT_SHELL_PERMISSION_RUST_BIN",
            "bun": "ROOT_SHELL_PERMISSION_BUN",
            "host": "ROOT_SHELL_PERMISSION_HOST",
            "project": "ROOT_SHELL_PERMISSION_PROJECT_DIR",
            "artifacts": "ROOT_SHELL_PERMISSION_ARTIFACT_DIR",
            "external": "ROOT_SHELL_PERMISSION_EXTERNAL_DIR",
        }
        inputs = {key: os.environ.get(name) for key, name in env_names.items()}
        missing = [name for key, name in env_names.items() if not inputs[key]]
        if missing:
            self.skipTest("Root-owned runtime inputs unavailable: " + ", ".join(missing))

        paths = {key: pathlib.Path(value).resolve() for key, value in inputs.items()}
        artifacts = paths["artifacts"]
        artifacts.mkdir(parents=True, exist_ok=True)
        manifest = {
            "requirements": list(REQUIREMENTS),
            "corpus": corpus,
            "inputs": {key: str(value) for key, value in paths.items()},
            "expected_cases": literal_cases,
            "actual": {"provider_requests": [], "provider_responses": [], "agents": [], "case_windows": []},
            "cleanup": [],
        }
        manifest_path = artifacts / "shell-permission-expected-manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")

        self.assertTrue(paths["project"].is_dir())
        self.assertTrue(paths["external"].is_dir())
        model = "local-shell-permission"
        project_id = "shellperm_c2"
        provider: LocalProvider | None = None
        Agent = load_agent_type()
        agents: list[Any] = []
        agent_labels: dict[int, str] = {}
        manual_closes: dict[str, dict[str, Any]] = {}
        manually_closed: set[int] = set()
        close_receipts: dict[int, dict[str, Any]] = {}
        cleanup_failures: list[str] = []
        databases: dict[int, pathlib.Path] = {}
        project_before = None
        expected_grants: list[dict[str, str]] = []
        sessions: dict[int, str] = {}
        current: dict[str, Any] = {"case": None, "agent": None, "itemID": None}
        failures: list[dict[str, str]] = []
        capture_failures: list[str] = []
        scenario_error: Exception | None = None

        def record():
            if provider is not None:
                manifest["actual"]["provider_requests"] = provider.requests.copy()
                manifest["actual"]["provider_responses"] = provider.responses.copy()
            manifest["actual"]["agent_observations"] = [{
                "label": agent_labels[id(agent)],
                "events": list(agent.events),
                "frames": list(agent.frames),
                "processExit": agent.process.poll() if agent.process else None,
                "stdoutPath": str(agent.output),
                "stdoutBytes": agent.output.stat().st_size if agent.output.exists() else None,
                "stdoutPartial": agent.output.read_text(errors="replace") if agent.output.exists() else None,
                "stderrPath": str(agent.error_output),
                "stderrBytes": agent.error_output.stat().st_size if agent.error_output.exists() else None,
                "stderrPartial": agent.error_output.read_text(errors="replace") if agent.error_output.exists() else None,
            } for agent in agents]
            manifest["actual"]["fixture_after"] = snapshot_tree(paths["project"])
            manifest["actual"]["saved_grants"] = expected_grants.copy()
            manifest["actual"]["manual_close_receipts"] = list(manual_closes.values())
            manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True, default=str) + "\n")

        def make_agent(label: str, db: pathlib.Path, config: pathlib.Path):
            command = [
                str(paths["rust"]), "agent", "--db", str(db), "--directory", str(paths["project"]),
                "--base-url", provider.base_url, "--model", model, "--bun", str(paths["bun"]),
                "--host", str(paths["host"]), "--step-accounting", "logical", "--restart-recovery", "managed",
                "--tool-policy", "shell", "--permission-config", str(config), "--max-active-sessions", "2",
                "--max-steps", "4", "--timeout-ms", "5000",
            ]
            agent = Agent(command, paths["artifacts"], "shellperm-" + label)
            agents.append(agent)
            agent_labels[id(agent)] = label
            manifest["actual"]["agents"].append({"label": label, "argv": command})
            agent.start()
            return agent

        manifest["actual"]["controller"] = []

        def send(agent, op, timeout=SESSION_SECONDS, **fields):
            started = time.monotonic()
            deadline = started + timeout
            if op in ("session.awaitIdle", "session.history") and current.get("settlement_deadline"):
                deadline = current["settlement_deadline"]
            reply = agent.send(op, _deadline=deadline, **fields)
            received = time.monotonic()
            manifest["actual"]["controller"].append({"agent": agent_labels[id(agent)], "op": op,
                "fields": fields, "reply": reply, "elapsed": received - started, "deadline": deadline})
            record()
            if reply.get("ok") and op in ("session.prompt", "session.permission.reply", "session.interrupt"):
                current["settlement_deadline"] = received + SETTLEMENT_SECONDS
            return reply

        def event_frames(agent, name: str, item_id: str | None = None, call_id: str | None = None):
            return [
                entry["frame"] for entry in list(agent.events)
                if entry["frame"].get("event") == name
                and (item_id is None or entry["frame"].get("itemID") == item_id)
                and (call_id is None or entry["frame"].get("callID") == call_id)
            ]

        def wait_until(predicate, seconds: float, reason: str):
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                if predicate():
                    return
                time.sleep(min(0.05, max(0, deadline - time.monotonic())))
            raise AssertionError(f"timed out waiting for {reason}")

        def make_config(case):
            config = paths["artifacts"] / f"shellperm-config-{case['case']}.json"
            rules = case.get("agentRules", corpus["default_agent_rules"])
            config.write_text(json.dumps({"projectID": project_id, "agentRules": rules}, indent=2) + "\n")
            return config

        def admit(agent, case, session_id):
            item_id = f"item_{case['case']}"
            sessions[case["case"]] = session_id
            current.update({"case": case, "agent": agent, "itemID": item_id, "sessionID": session_id})
            current["fixture_before"] = snapshot_tree(paths["project"])
            marker = f"CASE_{case['callID']}"
            response = send(agent, "session.prompt", sessionID=session_id, itemID=item_id, text=marker, resume=True)
            self.assertTrue(response["ok"], response)
            wait_until(lambda: any(marker in str(req["newest_user"]) for req in provider.requests), READY_SECONDS, "current provider request")
            return item_id

        def provider_request_for(marker):
            matches = [record["request"] for record in provider.requests if marker in str(record["newest_user"])]
            self.assertTrue(matches, f"provider request missing for {marker}")
            return matches[-1]

        def permission_request(agent, session_id, item_id, case):
            got = []
            def present():
                reply = send(agent, "session.permission.list", sessionID=session_id,
                             timeout=PERMISSION_SECONDS)
                got[:] = reply.get("result", [])
                return any(request.get("source", {}).get("id") == case["callID"] for request in got)
            wait_until(present, SETTLEMENT_SECONDS, "current permission request")
            request = next(r for r in got if r["source"]["id"] == case["callID"])
            self.assertEqual({key: request[key] for key in ("action", "resources", "save")}, {
                "action": "shell", "resources": case["resources"], "save": case["save"],
            })
            self.assertEqual(request["sessionID"], session_id)
            self.assertEqual(request["source"]["type"], "tool")
            self.assertNotIn("metadata", request)
            asked = event_frames(agent, "permission.asked")
            self.assertTrue(any(frame.get("id") == request["id"] for frame in asked))
            tree_at_ask = snapshot_tree(paths["project"])
            observation = {"case": case["case"], "request": request, "eventsAtAsk": list(agent.events),
                           "providerRequestsAtAsk": provider.requests.copy(), "fixtureBefore": current["fixture_before"],
                           "fixtureAtAsk": tree_at_ask}
            manifest["actual"]["case_windows"].append(observation)
            record()
            self.assertEqual(tree_at_ask, current["fixture_before"], "project files changed before permission decision")
            self.assertEqual(len([entry for entry in provider.requests
                                  if f"CASE_{case['callID']}" in str(entry["newest_user"])]), 1)
            case_responses = [entry for entry in provider.responses if entry.get("case") == case["case"]]
            self.assertEqual(len(case_responses), 1)
            self.assertEqual(case_responses[0]["answer"].get("tool_call"), case["callID"])
            self.assertFalse(any(m.get("role") == "tool" and m.get("tool_call_id") == case["callID"]
                                 for request_record in provider.requests
                                 for m in request_record["request"].get("messages", [])))
            return request

        def assistant_id(agent, item_id, call_id):
            history = send(agent, "session.history", sessionID=current["sessionID"])["result"]
            for message in history["messages"]:
                if message.get("role") == "assistant":
                    if any(call.get("id") == call_id for call in message.get("tool_calls", [])):
                        return message["id"]
            return None

        self.assistant_id = assistant_id

        def settle(agent, session_id, item_id, expected_status="completed"):
            idle = send(agent, "session.awaitIdle", sessionID=session_id)
            self.assertTrue(idle.get("ok"), idle)
            def history():
                result = send(agent, "session.history", sessionID=session_id)
                self.assertTrue(result.get("ok"), result)
                return result["result"]
            result = history()
            self.assertEqual(result["lastExecution"]["itemID"], item_id)
            self.assertEqual(result["lastExecution"]["status"], expected_status)
            case = current.get("case", {})
            if case.get("callID"):
                assistant = next(m for m in result["messages"] if m.get("role") == "assistant"
                                 and any(call.get("id") == case["callID"] for call in m.get("tool_calls", [])))
                call = next(call for call in assistant["tool_calls"] if call.get("id") == case["callID"])
                self.assertEqual(call.get("function", {}).get("name"), "shell")
                self.assertEqual(json.loads(call["function"]["arguments"]), case["arguments"])
                for frame in event_frames(agent, "permission.asked"):
                    if frame.get("source", {}).get("id") == case["callID"]:
                        self.assertEqual(frame["source"]["messageID"], assistant["id"])
            before = current.get("fixture_before", {})
            after = snapshot_tree(paths["project"])
            changed = {path: after.get(path) for path in set(before) | set(after) if before.get(path) != after.get(path)}
            expected_change = {}
            if current.get("case", {}).get("case") == 3:
                expected_change = {"markers/redirect.txt": {"type": "file", "hex": "52454449520a",
                                                                  "sha256": hashlib.sha256(b"REDIR\n").hexdigest()}}
            self.assertEqual(changed, expected_change)
            manifest["actual"]["case_windows"].append({
                "case": current.get("case", {}).get("case"), "itemID": item_id,
                "history": result, "fixture_before": before, "fixture_after": after,
            })
            return result

        def no_child(agent, item_id, call_id):
            self.assertEqual(event_frames(agent, "tool.started", item_id, call_id), [])
            self.assertEqual(event_frames(agent, "tool.output", item_id, call_id), [])

        def provider_case(case, expected_calls, expects_done):
            marker = f"CASE_{case['callID']}"
            requests = [entry for entry in provider.requests if marker in str(entry["newest_user"])]
            responses = [entry for entry in provider.responses if entry.get("case") == case["case"]]
            self.assertEqual(len(requests), expected_calls, {"case": case["case"], "requests": requests})
            self.assertEqual(len(responses), expected_calls, {"case": case["case"], "responses": responses})
            self.assertEqual(responses[0]["answer"].get("tool_call"), case["callID"])
            continuations = [entry for entry in responses if entry["answer"].get("content") == "SHELL_DONE"]
            self.assertEqual(len(continuations), 1 if expects_done else 0)
            if expects_done:
                self.assertEqual(responses[-1]["answer"], {"role": "assistant", "content": "SHELL_DONE"})

        def approve(agent, session_id, item_id, case, decision="once", message=None):
            request = permission_request(agent, session_id, item_id, case)
            no_child(agent, item_id, case["callID"])
            kwargs = {"sessionID": session_id, "requestID": request["id"], "decision": decision}
            if message is not None:
                kwargs["message"] = message
            reply = send(agent, "session.permission.reply", timeout=PERMISSION_SECONDS, **kwargs)
            self.assertTrue(reply["ok"], reply)
            expected_reply = "always" if decision == "always" else decision
            self.assertTrue(any(frame.get("requestID") == request["id"] and frame.get("reply") == expected_reply
                                for frame in event_frames(agent, "permission.replied")))
            return request

        def finish_success(agent, session_id, item_id, case):
            history = settle(agent, session_id, item_id)
            complete = [f for f in event_frames(agent, "tool.completed", item_id, case["callID"])]
            self.assertEqual(len(complete), 1)
            content = json.loads(complete[0]["content"])
            expected_stdout = case.get("stdout", "")
            if "stdout_template" in case:
                expected_stdout = case["stdout_template"].replace("ABS_PROJECT", str(paths["project"]))
            if case.get("stdout_kind") == "one git version line":
                self.assertRegex(content["stdout"], r"^git version .+\n$")
                expected_stdout = content["stdout"]
            self.assertEqual(content, {"stdout": expected_stdout, "stderr": "", "exit": 0,
                                       "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
            tool_message = next(m for m in history["messages"] if m.get("role") == "tool" and m.get("tool_call_id") == case["callID"])
            self.assertEqual(tool_message.get("content"), complete[0]["content"])
            assistant = next(m for m in history["messages"] if m.get("role") == "assistant"
                             and any(call.get("id") == case["callID"] for call in m.get("tool_calls", [])))
            call = next(call for call in assistant["tool_calls"] if call.get("id") == case["callID"])
            self.assertEqual(call.get("function", {}).get("name"), "shell")
            self.assertEqual(json.loads(call["function"]["arguments"]), case["arguments"])
            asked = [f for f in event_frames(agent, "permission.asked")
                     if f.get("source", {}).get("id") == case["callID"]]
            if asked:
                self.assertEqual(asked[-1]["source"]["messageID"], assistant["id"])
            self.assertTrue(any(m.get("role") == "tool" and m.get("tool_call_id") == case["callID"]
                                and m.get("content") == complete[0]["content"]
                                for request in provider.requests for m in request["request"]["messages"]))
            provider_case(case, 2, True)
            return complete[0]

        def completed_error(agent, item_id, case, code, message, model_type, output_message=None):
            frames = event_frames(agent, "tool.completed", item_id, case["callID"])
            self.assertEqual(len(frames), 1)
            frame = frames[0]
            self.assertEqual(frame.get("output"), {"type": "error", "code": code,
                                                    "message": output_message if output_message is not None else message})
            self.assertTrue(frame.get("isError"))
            self.assertEqual(frame.get("content"), json.dumps({
                    "error": {"type": model_type, "message": message}, "content": []}, separators=(",", ":")))
            return frame

        def assert_error_correlation(history, case, content):
            assistant = next(m for m in history["messages"] if m.get("role") == "assistant"
                             and any(call.get("id") == case["callID"] for call in m.get("tool_calls", [])))
            call = next(call for call in assistant["tool_calls"] if call.get("id") == case["callID"])
            self.assertEqual(call.get("function", {}).get("name"), "shell")
            self.assertEqual(json.loads(call["function"]["arguments"]), case["arguments"])
            tool = next(m for m in history["messages"] if m.get("role") == "tool"
                        and m.get("tool_call_id") == case["callID"])
            self.assertEqual(tool.get("content"), content)
            self.assertTrue(any(m.get("role") == "tool" and m.get("tool_call_id") == case["callID"]
                                and m.get("content") == content
                                for record in provider.requests for m in record["request"]["messages"]))

        def followup(agent, session_id, case_no, prior_call_id=None, prior_content=None):
            marker = f"NEXT_{case_no}"
            item_id = f"next_{case_no}"
            current.update({"case": {"case": None}, "agent": agent, "itemID": item_id,
                            "sessionID": session_id, "fixture_before": snapshot_tree(paths["project"])})
            result = send(agent, "session.prompt", sessionID=session_id, itemID=item_id,
                          text=marker, resume=True)
            self.assertTrue(result["ok"], result)
            wait_until(lambda: any(marker in str(req["newest_user"]) for req in provider.requests),
                       READY_SECONDS, "fresh followup provider request")
            self.assertEqual(len([req for req in provider.requests if marker in str(req["newest_user"])]), 1)
            next_responses = [response for response in provider.responses if marker in str(response.get("newest_user", ""))]
            self.assertEqual(len(next_responses), 1)
            self.assertEqual(next_responses[0]["answer"], {"role": "assistant", "content": "NEXT_DONE"})
            if prior_call_id is not None:
                request = provider_request_for(marker)
                previous = [m for m in request["messages"] if m.get("role") == "tool"
                            and m.get("tool_call_id") == prior_call_id]
                self.assertTrue(previous, f"prior tool result missing from {marker}")
                self.assertEqual(previous[-1].get("content"), prior_content)
                self.assertFalse({"output", "metadata", "isError"} & set(previous[-1]))
            history = settle(agent, session_id, item_id)
            self.assertTrue(any(m.get("role") == "assistant" and "NEXT_DONE" in str(m.get("content", ""))
                                for m in history["messages"]))
            return history

        def natural_close(receipt):
            return bool(receipt and receipt.get("reply", {}).get("ok") and receipt.get("exit") == 0
                        and receipt.get("elapsed", CLOSE_SECONDS + 1) <= CLOSE_SECONDS
                        and receipt.get("fallback") is None and not receipt.get("errors")
                        and receipt.get("reaped") and receipt.get("readerStopped")
                        and receipt.get("stdinClosed") and receipt.get("stdoutClosed"))

        def new_session_agent(case, label, shared_db=None, permissions=None):
            db = shared_db or paths["artifacts"] / f"shellperm-{case['case']}.db"
            databases[case["case"]] = db
            owned = make_agent(label, db, make_config(case))
            sid = f"session_{case['case']}"
            fields = {"sessionID": sid}
            if permissions is not None:
                fields["permissions"] = permissions
            self.assertTrue(send(owned, "session.create", **fields)["ok"])
            return owned, sid, db

        try:
            provider = LocalProvider(model, cases)
            provider.start()
            project_before = snapshot_tree(paths["project"])
            cases[18]["arguments"]["workdir"] = str(paths["external"])
            # Cases 1–7 each use a fresh permission profile and Session.
            for case in cases[:7]:
                owned, sid, _ = new_session_agent(case, f"case-{case['case']}")
                if case["case"] == 1:
                    sessions[1] = sid
                item = admit(owned, case, sid)
                request = approve(owned, sid, item, case)
                completed = finish_success(owned, sid, item, case)
                manifest["actual"]["case_windows"].append({"case": case["case"], "request": request,
                    "completion": completed, "history": send(owned, "session.history", sessionID=sid)["result"]})
                if case["case"] == 6:
                    self.assertEqual(json.loads(completed["content"])["stdout"], str(paths["project"] / "sub dir") + "\n")
                if case["case"] == 7:
                    self.assertRegex(json.loads(completed["content"])["stdout"], r"^git version .+\n$")
                self.assertEqual(send(owned, "permission.saved.list", projectID=project_id)["result"], [])

            # Case 8: denied tools are unavailable, even for a forced model call.
            case = cases[7]
            owned, sid, _ = new_session_agent(case, "case-8")
            item = admit(owned, case, sid)
            self.assertNotIn("shell", [tool.get("function", {}).get("name")
                                        for tool in provider_request_for(f"CASE_{case['callID']}").get("tools", [])])
            self.assertEqual(send(owned, "session.permission.list", sessionID=sid, timeout=PERMISSION_SECONDS)["result"], [])
            no_child(owned, item, case["callID"])
            history = settle(owned, sid, item)
            error_frame = completed_error(owned, item, case, "TOOL_UNAVAILABLE", corpus["errors"]["unavailable"]["message"], "tool.execution")
            assert_error_correlation(history, case, error_frame["content"])
            provider_case(case, 2, True)
            followup(owned, sid, 8, case["callID"], error_frame["content"])

            # Case 9: a Session denial overrides the project-wide allow rule.
            case = cases[8]
            owned, sid, _ = new_session_agent(case, "case-9", permissions=case["sessionRules"])
            item = admit(owned, case, sid)
            self.assertIn("shell", [tool.get("function", {}).get("name")
                                     for tool in provider_request_for(f"CASE_{case['callID']}").get("tools", [])])
            no_child(owned, item, case["callID"])
            history = settle(owned, sid, item)
            error_frame = completed_error(owned, item, case, "PERMISSION_DENIED", corpus["errors"]["runtime_deny"]["message"],
                            "permission.rejected", corpus["errors"]["runtime_deny"]["native_message"].replace(
                                "COMPLETE_LITERAL_COMMAND", case["arguments"]["command"]))
            assert_error_correlation(history, case, error_frame["content"])
            provider_case(case, 2, True)

            # Case 10 repeats case 1 in the same Session: once must ask again.
            case = cases[9]
            first_agent = next(a for a in agents if agent_labels[id(a)] == "case-1")
            sid = sessions[1]
            item = admit(first_agent, case, sid)
            request = approve(first_agent, sid, item, case)
            self.assertEqual(request["save"], case["save"])
            finish_success(first_agent, sid, item, case)
            self.assertEqual(send(first_agent, "permission.saved.list", projectID=project_id)["result"], [])

            # Cases 11 and 12 share the database across an explicit restart.
            case = cases[10]
            owned, sid, restart_db = new_session_agent(case, "case-11")
            item = admit(owned, case, sid)
            request = approve(owned, sid, item, case, decision="always")
            completion = finish_success(owned, sid, item, case)
            grant_list = send(owned, "permission.saved.list", projectID=project_id)["result"]
            self.assertEqual([(g["action"], g["resource"]) for g in grant_list], [("shell", "git --version *")])
            expected_grants[:] = [{"action": "shell", "resource": "git --version *"}]
            receipt = owned.close()
            manual_closes["case-11-restart"] = {"agent": "case-11", **receipt}
            close_receipts[id(owned)] = receipt
            manually_closed.add(id(owned))
            manifest["cleanup"].append({"agent": "case-11", "receipt": receipt})
            record()
            if not natural_close(receipt):
                cleanup_failures.append("case-11 did not close naturally")

            case = cases[11]
            owned = make_agent("case-12-restart", restart_db, make_config(cases[10]))
            current["settlement_deadline"] = time.monotonic() + SESSION_SECONDS
            idle = send(owned, "session.awaitIdle", sessionID=sessions[11])
            self.assertTrue(idle.get("ok"), idle)
            self.assertIsNone(idle.get("result"), idle)
            sid = "session_12"
            self.assertTrue(send(owned, "session.create", sessionID=sid)["ok"])
            item = admit(owned, case, sid)
            self.assertEqual(send(owned, "session.permission.list", sessionID=sid, timeout=PERMISSION_SECONDS)["result"], [])
            completion = finish_success(owned, sid, item, case)
            self.assertEqual(send(owned, "permission.saved.list", projectID=project_id)["result"], grant_list)
            self.assertRegex(json.loads(completion["content"])["stdout"], r"^git version .+\n$")

            # Cases 13–18 exercise correction, rejection, interruption and close.
            case = cases[12]
            owned, sid, _ = new_session_agent(case, "case-13")
            item = admit(owned, case, sid)
            feedback = case["feedback"]
            request = approve(owned, sid, item, case, decision="reject", message=feedback)
            history = settle(owned, sid, item)
            error_frame = completed_error(owned, item, case, "PERMISSION_CORRECTED", feedback, "permission.rejected")
            expected_error_content = json.dumps({"error": {"type": "permission.rejected", "message": feedback}, "content": []}, separators=(",", ":"))
            self.assertEqual(error_frame["content"], expected_error_content)
            assert_error_correlation(history, case, error_frame["content"])
            tool_message = next(m for m in history["messages"] if m.get("role") == "tool" and m.get("tool_call_id") == case["callID"])
            self.assertTrue(tool_message.get("isError"))
            no_child(owned, item, case["callID"])
            self.assertFalse((paths["project"] / "markers/feedback.txt").exists())
            provider_case(case, 2, True)
            followup(owned, sid, 13, case["callID"], error_frame["content"])
            self.assertFalse((paths["project"] / "markers/feedback.txt").exists())
            self.assertEqual(send(owned, "permission.saved.list", projectID=project_id)["result"], [])

            case = cases[13]
            owned, sid, _ = new_session_agent(case, "case-14")
            item = admit(owned, case, sid)
            request = permission_request(owned, sid, item, case)
            no_child(owned, item, case["callID"])
            self.assertTrue(send(owned, "session.permission.reply", timeout=PERMISSION_SECONDS,
                                 sessionID=sid, requestID=request["id"], decision="reject")["ok"])
            settle(owned, sid, item, "interrupted")
            self.assertEqual(event_frames(owned, "tool.completed", item, case["callID"]), [])
            followup(owned, sid, 14, case["callID"], json.dumps({"error": {"type": "aborted", "message": corpus["errors"]["plain_reject"]["message"]}, "content": []}, separators=(",", ":")))
            provider_case(case, 1, False)

            case = cases[14]
            owned, sid, _ = new_session_agent(case, "case-15")
            item = admit(owned, case, sid)
            request = permission_request(owned, sid, item, case)
            no_child(owned, item, case["callID"])
            self.assertTrue(send(owned, "session.interrupt", sessionID=sid, awaitSettlement=True)["ok"])
            stale = send(owned, "session.permission.reply", timeout=PERMISSION_SECONDS,
                         sessionID=sid, requestID=request["id"], decision="once")
            self.assertFalse(stale["ok"])
            self.assertEqual(stale["error"]["code"], "PERMISSION_NOT_FOUND")
            settle(owned, sid, item, "interrupted")
            self.assertEqual(event_frames(owned, "tool.completed", item, case["callID"]), [])
            followup(owned, sid, 15, case["callID"], json.dumps({"error": {"type": "aborted", "message": corpus["errors"]["interrupt_pending"]["message"]}, "content": []}, separators=(",", ":")))
            provider_case(case, 1, False)

            case = cases[15]
            owned, sid, _ = new_session_agent(case, "case-16")
            item = admit(owned, case, sid)
            request = approve(owned, sid, item, case)
            def running_and_ready():
                started = event_frames(owned, "tool.started", item, case["callID"])
                stdout = "".join(f.get("text", "") for f in event_frames(owned, "tool.output", item, case["callID"])
                                 if f.get("stream") == "stdout")
                return len(started) == 1 and isinstance(started[0].get("pid"), int) and started[0]["pid"] > 0 and "READY\n" in stdout
            wait_until(running_and_ready, READY_SECONDS, "current tool child start and READY output")
            started = event_frames(owned, "tool.started", item, case["callID"])
            self.assertEqual(len(started), 1)
            self.assertIsInstance(started[0].get("pid"), int)
            self.assertGreater(started[0]["pid"], 0)
            stdout = "".join(f.get("text", "") for f in event_frames(owned, "tool.output", item, case["callID"])
                             if f.get("stream") == "stdout")
            self.assertIn("READY\n", stdout)
            self.assertTrue(send(owned, "session.interrupt", sessionID=sid, awaitSettlement=True)["ok"])
            time.sleep(3)
            self.assertFalse((paths["project"] / "markers/late.txt").exists())
            history = settle(owned, sid, item, "interrupted")
            self.assertEqual(event_frames(owned, "tool.completed", item, case["callID"]), [])
            cancellation = event_frames(owned, "tool.aborted", item, case["callID"])
            self.assertEqual(len(cancellation), 1)
            cancelled_output = cancellation[0].get("output")
            self.assertIsInstance(cancelled_output, dict)
            self.assertTrue(cancelled_output.get("cancelled"))
            for field in ("stdout", "stderr", "exit", "signal", "timedOut", "truncated"):
                self.assertIn(field, cancelled_output)
            self.assertEqual(cancelled_output["stdout"], "READY\n")
            self.assertEqual(cancelled_output["stderr"], "")
            manifest["actual"]["case_windows"].append({"case": 16, "cancellationOutput": cancelled_output})
            record()
            self.assertTrue(any(m.get("role") == "assistant" and
                                any(call.get("id") == case["callID"] for call in m.get("tool_calls", []))
                                for m in history["messages"]))
            aborted_tool = next(m for m in history["messages"] if m.get("role") == "tool"
                                and m.get("tool_call_id") == case["callID"])
            self.assertEqual(aborted_tool.get("status"), "aborted")
            self.assertTrue(aborted_tool.get("isError"))
            self.assertEqual(aborted_tool.get("output"), cancelled_output)
            self.assertEqual(aborted_tool.get("content"),
                             '{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}')
            followup(owned, sid, 16, case["callID"], json.dumps({"error": {"type": "aborted", "message": corpus["errors"]["interrupt_pending"]["message"]}, "content": []}, separators=(",", ":")))
            provider_case(case, 1, False)

            case = cases[16]
            owned, sid, _ = new_session_agent(case, "case-17")
            item = admit(owned, case, sid)
            request = permission_request(owned, sid, item, case)
            no_child(owned, item, case["callID"])
            time.sleep(1.2)
            no_child(owned, item, case["callID"])
            self.assertTrue(send(owned, "session.permission.reply", timeout=PERMISSION_SECONDS,
                                 sessionID=sid, requestID=request["id"], decision="once")["ok"])
            completion = finish_success(owned, sid, item, case)
            self.assertEqual(json.loads(completion["content"])["stdout"], "AFTER_APPROVAL\n")

            case = cases[17]
            owned, sid, _ = new_session_agent(case, "case-18")
            item = admit(owned, case, sid)
            request = permission_request(owned, sid, item, case)
            no_child(owned, item, case["callID"])
            receipt = owned.close()
            manual_closes["case-18"] = {"agent": "case-18", **receipt}
            close_receipts[id(owned)] = receipt
            manually_closed.add(id(owned))
            manifest["cleanup"].append({"agent": "case-18", "receipt": receipt})
            record()
            if not natural_close(receipt):
                cleanup_failures.append("case-18 did not close naturally")
            self.assertEqual(snapshot_tree(paths["project"]), current["fixture_before"])
            self.assertFalse(any(m.get("role") == "tool" and m.get("tool_call_id") == case["callID"]
                                 for m in provider_request_for(f"CASE_{case['callID']}")["messages"]))
            provider_case(case, 1, False)

            # Native-only supplied-workdir and symlink guards.
            for case, label in ((cases[18], "case-19"), (cases[19], "case-20")):
                owned, sid, _ = new_session_agent(case, label)
                item = admit(owned, case, sid)
                no_child(owned, item, case["callID"])
                history = settle(owned, sid, item)
                error_frame = completed_error(owned, item, case, "EXTERNAL_DIRECTORY_UNSUPPORTED",
                                              corpus["errors"]["external_guard"]["message"], "tool.execution")
                assert_error_correlation(history, case, error_frame["content"])
                provider_case(case, 2, True)
            record()
        except Exception as exc:
            scenario_error = exc
            failures.append({"case": current.get("case", {}).get("case"), "error": f"{type(exc).__name__}: {exc}"})
            try:
                record()
            except Exception as capture_exc:
                capture_failures.append(f"failure-time capture raised {type(capture_exc).__name__}: {capture_exc}")
            raise
        finally:
            for owned in reversed(agents):
                label = agent_labels[id(owned)]
                if id(owned) in manually_closed:
                    continue
                try:
                    receipt = owned.close()
                    close_receipts[id(owned)] = receipt
                    manifest["cleanup"].append({"agent": label, "receipt": receipt})
                    if not natural_close(receipt):
                        cleanup_failures.append(f"{label} did not close naturally")
                except Exception as exc:
                    detail = f"{type(exc).__name__}: {exc}"
                    cleanup_failures.append(f"{label} close raised {detail}")
                    manifest["cleanup"].append({"agent": label, "error": detail})
            if provider is not None:
                try:
                    provider_cleanup = provider.close()
                    manifest["cleanup"].append({"provider": provider_cleanup})
                    if not provider_cleanup.get("threadStopped") or provider_cleanup.get("errors"):
                        cleanup_failures.append(f"provider cleanup incomplete: {provider_cleanup}")
                except Exception as exc:
                    detail = f"{type(exc).__name__}: {exc}"
                    cleanup_failures.append(f"provider close raised {detail}")
                    manifest["cleanup"].append({"providerError": detail})
            for db in set(databases.values()):
                for candidate in (db, pathlib.Path(str(db) + "-wal"), pathlib.Path(str(db) + "-shm")):
                    try:
                        candidate.unlink(missing_ok=True)
                        manifest["cleanup"].append({"database": str(candidate), "removed": True})
                    except Exception as exc:
                        detail = f"{type(exc).__name__}: {exc}"
                        cleanup_failures.append(f"database cleanup failed for {candidate}: {detail}")
                        manifest["cleanup"].append({"database": str(candidate), "error": detail})
            try:
                manifest["actual"]["fixture_before"] = project_before
            except Exception as exc:
                capture_failures.append(f"initial fixture snapshot capture raised {type(exc).__name__}: {exc}")
            try:
                manifest["actual"]["fixture_after"] = snapshot_tree(paths["project"])
            except Exception as exc:
                capture_failures.append(f"final fixture snapshot capture raised {type(exc).__name__}: {exc}")
            manifest["actual"]["failures"] = failures
            manifest["actual"]["cleanup_failures"] = cleanup_failures
            manifest["actual"]["capture_failures"] = capture_failures
            manifest["actual"]["saved_grants"] = expected_grants
            try:
                record()
            except Exception as exc:
                capture_failures.append(f"final observation capture/persistence raised {type(exc).__name__}: {exc}")
                manifest["actual"]["capture_failures"] = capture_failures
            try:
                manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True, default=str) + "\n")
            except Exception as exc:
                capture_failures.append(f"final manifest persistence raised {type(exc).__name__}: {exc}")
            if scenario_error is None:
                self.assertEqual(capture_failures, [])
            if scenario_error is None:
                self.assertEqual(set(close_receipts), {id(agent) for agent in agents})
                self.assertTrue(all(natural_close(receipt) for receipt in close_receipts.values()), close_receipts)
                self.assertEqual(cleanup_failures, [])


if __name__ == "__main__":
    unittest.main()
