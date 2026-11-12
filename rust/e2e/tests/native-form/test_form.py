"""Public-contract integration cases for native forms (M4.07.b).

The coordinator runs this module with the supplied native binary and isolated
loopback provider. This module intentionally performs no source inspection.
"""
import importlib.util
import hashlib
import json
import os
import pathlib
import shutil
import stat
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


C = pathlib.Path(__file__).resolve().parents[4]
AGENT_MODULE = C / "rust/e2e/tests/native-search/test_search.py"
spec = importlib.util.spec_from_file_location("approved_jsonl_agent", AGENT_MODULE)
Agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(Agent)
Agent = Agent.Agent

QUESTIONS = {"questions": [
    {"question": "Choose color", "header": "Color", "options": [{"label": "Blue", "description": "Cool"}]},
    {"question": "Choose features", "header": "Features", "multiple": True, "options": [{"label": "Fast", "description": "Speed"}, {"label": "Small", "description": "Size"}]},
]}
CONTINUE_QUESTION = {"questions": [{"question": "Continue?", "header": "Decision", "options": [{"label": "Yes", "description": "Proceed"}]}]}
QUESTION_ANSWER = {"q0": "Other", "q1": ["Fast", "Small"]}
QUESTION_FIELDS = [
    {"key": "q0", "type": "string", "title": "Color", "description": "Choose color", "options": [{"value": "Blue", "label": "Blue", "description": "Cool"}], "custom": True},
    {"key": "q1", "type": "multiselect", "title": "Features", "description": "Choose features", "options": [{"value": "Fast", "label": "Fast", "description": "Speed"}, {"value": "Small", "label": "Small", "description": "Size"}], "custom": True},
]
CONTINUE_FIELDS = [{"key": "q0", "type": "string", "title": "Decision", "description": "Continue?", "options": [{"value": "Yes", "label": "Yes", "description": "Proceed"}], "custom": True}]
TYPED_FIELDS = [
    {"key": "name", "type": "string", "required": True, "hidden": True, "default": "AB", "minLength": 2, "maxLength": 4, "pattern": "^[A-Z]+$"},
    {"key": "ratio", "type": "number", "minimum": 0.5, "maximum": 1.5},
    {"key": "count", "type": "integer", "minimum": 1, "maximum": 3},
    {"key": "enabled", "type": "boolean", "required": True},
    {"key": "tags", "type": "multiselect", "required": True, "options": [{"value": "alpha", "label": "Alpha"}, {"value": "beta", "label": "Beta"}], "minItems": 1, "maxItems": 2, "default": ["alpha"]},
    {"key": "ack", "type": "external", "url": "https://example.invalid/owned-form"},
]
TYPED_ANSWER = {"name": "AB", "ratio": 0.5, "count": 3, "enabled": False, "tags": ["alpha", "alpha"], "ack": True}


class Provider:
    """Small local OpenAI-compatible streaming fixture with retained exchanges."""
    def __init__(self):
        self.requests = []
        self.responses = []
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                with owner.lock:
                    owner.requests.append(body)
                    request_number = len(owner.requests)
                messages = body.get("messages", [])
                user_index = next((i for i in range(len(messages) - 1, -1, -1) if messages[i].get("role") == "user"), -1)
                marker = str(messages[user_index].get("content", "")) if user_index >= 0 else ""
                current_calls = [call for message in messages[user_index + 1:] if message.get("role") == "assistant" for call in message.get("tool_calls", [])]
                current_call = current_calls[-1] if current_calls else None
                current_result = next((m for m in messages[user_index + 1:] if m.get("role") == "tool" and current_call and m.get("tool_call_id") == current_call.get("id")), None)
                if marker.startswith("NEXT:"):
                    chunk = {"id": "form", "object": "chat.completion.chunk", "created": 1, "model": "local-form", "choices": [{"index": 0, "delta": {"content": "NEXT_DONE"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
                elif current_call and current_result:
                    result_output = current_result.get("output", {})
                    text = "NEXT_DONE" if result_output.get("code") == "INVALID_ARGUMENTS" else "FORM_DONE"
                    chunk = {"id": "form", "object": "chat.completion.chunk", "created": 1, "model": "local-form", "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
                else:
                    call_id = "call_" + str(request_number)
                    args = marker.split("ARGS:", 1)[1] if "ARGS:" in marker else json.dumps(QUESTIONS)
                    delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": call_id, "type": "function", "function": {"name": "question", "arguments": args}}]}
                    chunk = {"id": "form", "object": "chat.completion.chunk", "created": 1, "model": "local-form", "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
                    terminal = {"id": "form", "object": "chat.completion.chunk", "created": 1, "model": "local-form", "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    response = "data: " + json.dumps(chunk) + "\n\ndata: " + json.dumps(terminal) + "\n\ndata: [DONE]\n\n"
                    with owner.lock:
                        owner.responses.append(response)
                    self.wfile.write(response.encode())
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                response = "data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n\n"
                with owner.lock:
                    owner.responses.append(response)
                self.wfile.write(response.encode())

            def log_message(self, *_):
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:%d/v1" % self.server.server_port

    def close(self):
        errors = []
        for name, action in (("shutdown", self.server.shutdown), ("server_close", self.server.server_close), ("thread_join", lambda: self.thread.join(10))):
            try:
                action()
            except Exception as exc:
                errors.append({"operation": name, "error": type(exc).__name__})
        return {"errors": errors, "thread_alive": self.thread.is_alive()}


class NativeForm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bin = os.environ.get("ROOT_FORM_RUST_BIN")
        cls.bun = os.environ.get("ROOT_FORM_BUN")
        cls.host = os.environ.get("ROOT_FORM_HOST")
        cls.project = os.environ.get("ROOT_FORM_PROJECT_DIR")
        cls.artifacts = pathlib.Path(os.environ.get("ROOT_FORM_ARTIFACT_DIR", tempfile.mkdtemp(prefix="native-form-artifacts-")))
        if not all((cls.bin, cls.bun, cls.host, cls.project)):
            raise unittest.SkipTest("root did not supply native-form launch inputs")
        cls.artifacts.mkdir(parents=True, exist_ok=True)
        cls.manifest_path = cls.artifacts / "original-comparison-inputs.json"
        cls.manifest = json.loads(cls.manifest_path.read_text()) if cls.manifest_path.exists() else {"version": "1.0.2", "profiles": [], "cases": [], "cleanup": []}
        cls.manifest.setdefault("profiles", [])
        cls.manifest.setdefault("cases", [])
        cls.manifest.setdefault("cleanup", [])
        cls.manifest["version"] = "1.0.3"
        cls.save_manifest()

    @classmethod
    def save_manifest(cls):
        cls.manifest_path.write_text(json.dumps(cls.manifest, indent=2, ensure_ascii=False) + "\n")

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="native-form-"))
        self.db = self.tmp / "agent.sqlite"
        self.provider = Provider()
        self.agent = None
        self.cleanup_failures = []
        self.last_ack_at = None
        self.case = {"id": self.id().rsplit(".", 1)[-1], "reset": "fresh database and provider; new Session", "inputs": [], "expected": [], "trace": [], "observations": {}}
        self.__class__.manifest["cases"].append(self.case)
        self.__class__.save_manifest()

    def tearDown(self):
        had_agent = self.agent is not None
        close_result = None
        if self.agent:
            try:
                close_result = self.agent.close()
            except Exception as exc:
                close_result = {"exception": type(exc).__name__, "message": str(exc)}
            self.case["observations"]["close"] = close_result
            for name in ("output", "error_output"):
                try:
                    path = pathlib.Path(getattr(self.agent, name))
                    self.case["observations"][name] = {"path": str(path), "size": path.stat().st_size if path.exists() else None}
                except Exception as exc:
                    self.case["observations"][name + "_capture_error"] = type(exc).__name__
            try:
                self.case["observations"]["partial_public_frames"] = list(self.agent.frames)
            except Exception as exc:
                self.case["observations"]["partial_frames_error"] = type(exc).__name__
        try:
            self.case["observations"]["provider_requests"] = list(self.provider.requests)
            self.case["observations"]["provider_responses"] = list(self.provider.responses)
        except Exception as exc:
            self.case["observations"]["provider_capture_error"] = type(exc).__name__
        try:
            self.case["observations"]["project_directory_snapshot_after"] = self.project_snapshot()
        except Exception as exc:
            self.case["observations"]["project_snapshot_error"] = type(exc).__name__
        try:
            self.case["observations"]["provider_cleanup"] = self.provider.close()
        except Exception as exc:
            self.case["observations"]["provider_cleanup"] = {"exception": type(exc).__name__}
        cleanup = {"case": self.case["id"], "db": str(self.db), "removed": False}
        self.__class__.manifest["cleanup"].append(cleanup)
        try:
            self.__class__.save_manifest()
        except Exception as exc:
            self.cleanup_failures.append("manifest save failed: " + type(exc).__name__)
        try:
            shutil.rmtree(self.tmp)
        except FileNotFoundError:
            pass
        except Exception as exc:
            self.cleanup_failures.append("temporary data cleanup failed: " + type(exc).__name__)
        cleanup["removed"] = not self.tmp.exists()
        try:
            self.__class__.save_manifest()
        except Exception as exc:
            self.cleanup_failures.append("final manifest save failed: " + type(exc).__name__)

        if had_agent and not self.close_ok(close_result):
            self.cleanup_failures.append("Agent close did not meet the natural close contract")
        provider_cleanup = self.case["observations"].get("provider_cleanup", {})
        if provider_cleanup.get("errors") or provider_cleanup.get("exception") or provider_cleanup.get("thread_alive"):
            self.cleanup_failures.append("provider thread did not close cleanly")
        if self.tmp.exists():
            self.cleanup_failures.append("temporary DB directory remains")
        before = self.case["observations"].get("project_directory_snapshot_before")
        after = self.case["observations"].get("project_directory_snapshot_after")
        if before is None or after is None or before != after:
            self.cleanup_failures.append("owned project fixture changed or could not be snapshotted")
        if self.cleanup_failures:
            self.fail("; ".join(self.cleanup_failures))

    @staticmethod
    def close_ok(result):
        if not isinstance(result, dict):
            return False
        reply = result.get("reply", {})
        return bool(reply.get("ok")) and result.get("exit") == 0 and isinstance(result.get("elapsed"), (int, float)) and result["elapsed"] <= 10 and result.get("fallback") is None and not result.get("errors") and all(result.get(key) is True for key in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed"))

    def start(self, permission=None, max_sessions=2):
        command = [self.__class__.bin, "agent", "--db", str(self.db), "--directory", self.__class__.project, "--base-url", self.provider.url, "--model", "local-form", "--bun", self.__class__.bun, "--host", self.__class__.host, "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", "question", "--max-active-sessions", str(max_sessions), "--max-steps", "4", "--timeout-ms", "5000"]
        if permission:
            command.extend(["--permission-config", str(permission)])
        self.__class__.manifest["profiles"].append({"case": self.case["id"], "argv": command, "provider_url": self.provider.url, "database": str(self.db), "permission_config": str(permission) if permission else None})
        self.case["observations"]["project_directory_snapshot_before"] = self.project_snapshot()
        self.__class__.save_manifest()
        self.agent = Agent(command, self.__class__.artifacts, self.case["id"])
        ready_at = time.monotonic()
        ready = self.agent.start()
        self.case["observations"]["ready"] = {"result": str(ready), "elapsed": time.monotonic() - ready_at}
        self.case["observations"]["initial_frames"] = list(self.agent.frames)
        self.__class__.save_manifest()
        return self.agent

    def record(self, name, value):
        self.case["trace"].append({"name": name, "value": value, "at": time.time()})
        self.case["observations"]["events"] = list(self.agent.events) if self.agent else []
        self.case["observations"]["frames"] = list(self.agent.frames) if self.agent else []
        self.case["observations"]["provider_requests"] = list(self.provider.requests)
        self.case["observations"]["provider_responses"] = list(self.provider.responses)
        self.__class__.save_manifest()
        return value

    def create_session(self, agent, session_id=None, **extra):
        session_id = session_id or ("s_" + "".join(c if c.isalnum() or c in "_-" else "_" for c in self.case["id"])[:55])
        reply = agent.send("session.create", sessionID=session_id, _deadline=time.monotonic() + 15, **extra)
        self.last_ack_at = time.monotonic()
        return self.record("session.create", reply)

    def wait_for(self, predicate, seconds=15):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            time.sleep(0.05)
        return None

    def prompt_question(self, session_id, item_id, args=None, text="QUESTION"):
        content = text if args is None else "ARGS:" + json.dumps(args, separators=(",", ":"))
        event_start = len(self.agent.events)
        frame_start = len(self.agent.frames)
        began = time.monotonic()
        reply = self.agent.send("session.prompt", sessionID=session_id, itemID=item_id, text=content, resume=True, _deadline=began + 15)
        self.last_ack_at = time.monotonic()
        self.record("session.prompt", {"reply": reply, "event_start": event_start, "frame_start": frame_start, "elapsed": time.monotonic() - began})
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["result"], {"sessionID": session_id, "itemID": item_id})
        return reply

    def pending_form(self, session_id):
        return self.wait_for(lambda: (lambda r: r["result"] if r.get("ok") and r["result"] else None)(self.form_send(self.agent, "session.form.list", sessionID=session_id)))

    def list_forms(self, session_id):
        return self.record("session.form.list", self.form_send(self.agent, "session.form.list", sessionID=session_id))["result"]

    def settled_history(self, session_id, item_id, status="completed", deadline=None):
        began = time.monotonic()
        deadline = deadline or ((self.last_ack_at or began) + 15)
        latest = None
        while time.monotonic() < deadline:
            try:
                latest = self.agent.send("session.history", sessionID=session_id, _deadline=deadline)
            except TimeoutError:
                self.record("session.history.timeout", {"itemID": item_id, "status": status, "elapsed": time.monotonic() - began})
                return None
            execution = latest.get("result", {}).get("lastExecution") if latest.get("ok") else None
            terminal = bool(execution and execution.get("itemID") == item_id and execution.get("status") == status)
            self.record("session.history.poll", {"reply": latest, "itemID": item_id, "status": status, "terminal": terminal, "elapsed": time.monotonic() - began})
            if terminal:
                self.case["observations"].setdefault("histories", {})[item_id] = latest["result"]
                self.__class__.save_manifest()
                return latest["result"]
            time.sleep(0.05)
        self.record("session.history.timeout", {"reply": latest, "itemID": item_id, "status": status, "elapsed": time.monotonic() - began})
        return None

    def question_success(self, answer, item_suffix="q", expected_content=None):
        a = self.start()
        sid = self.create_session(a)["result"]["sessionID"]
        item = "item_" + item_suffix
        self.prompt_question(sid, item)
        forms = self.pending_form(sid)
        self.assertIsNotNone(forms, "question did not create a pending form")
        self.assertEqual(len(forms), 1)
        form = forms[0]
        self.assertEqual(form["fields"], QUESTION_FIELDS)
        self.assertEqual(form["title"], "Questions")
        created_event = next(e["frame"] for e in a.events if e["frame"].get("event") == "form.created" and e["frame"].get("form", {}).get("id") == form["id"])
        self.assertEqual(created_event["form"]["sessionID"], sid)
        before = len(a.frames)
        time.sleep(0.1)
        current_history = a.send("session.history", sessionID=sid, _deadline=time.monotonic() + 15)
        self.record("waiting-history", current_history)
        self.assertFalse(any(m.get("role") == "tool" for m in current_history["result"]["messages"]))
        self.assertEqual(len(self.provider.requests), 1)
        self.assertGreaterEqual(len(a.frames), before)
        reply = self.form_send(a, "session.form.reply", sessionID=sid, formID=form["id"], answer=answer)
        self.record("form-reply", reply)
        self.assertIsNone(reply["result"])
        settlement_deadline = self.last_ack_at + 15
        replied_event = next(e["frame"] for e in a.events if e["frame"].get("event") == "form.replied" and e["frame"].get("id") == form["id"])
        self.assertEqual(replied_event["sessionID"], sid)
        self.assertEqual(replied_event["answer"], answer)
        self.assertEqual(self.form_send(a, "session.form.get", sessionID=sid, formID=form["id"])["result"]["state"], {"status": "answered", "answer": answer})
        self.assertNotIn(form["id"], [f["id"] for f in self.form_send(a, "session.form.list", sessionID=sid)["result"]])
        hist = self.settled_history(sid, item, deadline=settlement_deadline)
        self.assertIsNotNone(hist, "question execution did not complete")
        self.case["observations"]["history"] = hist
        self.case["observations"]["provider_requests"] = list(self.provider.requests)
        self.__class__.save_manifest()
        self.assertEqual([tool["function"]["name"] for tool in self.provider.requests[0]["tools"]], ["question"])
        tool = next(m for m in hist["messages"] if m.get("role") == "tool")
        call_id = tool["tool_call_id"]
        self.assertEqual(form["metadata"]["kind"], "question")
        self.assertEqual(form["metadata"]["tool"]["id"], call_id)
        assistant = next(m for m in hist["messages"] if m.get("role") == "assistant" and any(c.get("id") == call_id for c in m.get("tool_calls", [])))
        self.assertEqual(form["metadata"]["tool"]["messageID"], assistant["id"])
        provider_call = next(call for m in self.provider.requests[1]["messages"] if m.get("role") == "assistant" for call in m.get("tool_calls", []) if call.get("id") == call_id)
        self.assertEqual(provider_call["function"]["name"], "question")
        self.assertEqual(json.loads(provider_call["function"]["arguments"]), QUESTIONS)
        pairs = [[answer.get("q0")] if answer.get("q0") is not None else [], answer.get("q1", [])]
        projection = {"output": {"answers": pairs}, "metadata": {"answers": pairs}, "isError": False}
        self.assertEqual({k: tool[k] for k in projection}, projection)
        content = expected_content or 'User has answered your questions: "Choose color"="Other", "Choose features"="Fast, Small". You can now continue with the user\'s answers in mind.'
        self.assertEqual(tool["content"], content)
        completion = next(e["frame"] for e in a.events if e["frame"].get("event") == "tool.completed" and e["frame"].get("callID") == call_id)
        self.assertEqual(completion["content"], tool["content"])
        for name in ("output", "metadata", "isError"):
            self.assertEqual(completion[name], tool[name])
        self.assertEqual(len(self.provider.requests), 2)
        provider_tool = next(m for m in self.provider.requests[1]["messages"] if m.get("role") == "tool" and m.get("tool_call_id") == call_id)
        self.assertEqual(provider_tool["content"], tool["content"])
        self.assertEqual(hist["messages"][-1]["content"], "FORM_DONE")
        return sid, item

    def test_group01_real_question_answer_projection_and_continuation(self):
        self.case["inputs"] = [{"group": 1, "questions": QUESTIONS, "answer": QUESTION_ANSWER}]
        self.case["expected"] = [{"form_title": "Questions", "form_fields": QUESTION_FIELDS, "form_metadata_kind": "question", "projection": {"output": {"answers": [["Other"], ["Fast", "Small"]]}, "metadata": {"answers": [["Other"], ["Fast", "Small"]]}, "isError": False}, "content": 'User has answered your questions: "Choose color"="Other", "Choose features"="Fast, Small". You can now continue with the user\'s answers in mind.', "requests": 2, "completion": "FORM_DONE"}]
        self.question_success(QUESTION_ANSWER, "success")

    def test_group02_empty_answers_render_unanswered(self):
        self.case["inputs"] = [{"group": 2, "questions": QUESTIONS, "answer": {}}]
        self.case["expected"] = [{"form_title": "Questions", "form_fields": QUESTION_FIELDS, "form_metadata_kind": "question", "projection": {"output": {"answers": [[], []]}, "metadata": {"answers": [[], []]}, "isError": False}, "content": 'User has answered your questions: "Choose color"="Unanswered", "Choose features"="Unanswered". You can now continue with the user\'s answers in mind.'}]
        self.question_success({}, "empty", 'User has answered your questions: "Choose color"="Unanswered", "Choose features"="Unanswered". You can now continue with the user\'s answers in mind.')

    def test_group03_invalid_question_arguments_recover_and_continue(self):
        invalid = [{"questions": []}, {"questions": [{"question": "Q", "header": "H", "options": [{"label": 1, "description": "D"}]}]}]
        self.case["inputs"] = [{"group": 3, "arguments": invalid}]
        self.case["expected"] = [{"classification": "INVALID_ARGUMENTS", "output": {"type": "error", "code": "INVALID_ARGUMENTS", "message": "Invalid question arguments"}, "content": "Invalid question arguments", "no_form": True, "next": "NEXT_DONE"}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        for i, args in enumerate(invalid):
            item = "item_bad_" + str(i)
            event_start = len(a.events)
            request_start = len(self.provider.requests)
            self.prompt_question(sid, item, args=args)
            history = self.settled_history(sid, item)
            self.assertIsNotNone(history)
            self.assertFalse(self.list_forms(sid))
            completed = next(e["frame"] for e in a.events[event_start:] if e["frame"].get("event") == "tool.completed" and e["frame"].get("name") == "question")
            call_id = completed["callID"]
            tool = next(m for m in history["messages"] if m.get("role") == "tool" and m.get("tool_call_id") == call_id)
            self.assertTrue(tool["isError"])
            self.assertEqual(tool["content"], "Invalid question arguments")
            error = {"type": "error", "code": "INVALID_ARGUMENTS", "message": "Invalid question arguments"}
            self.assertEqual(tool["output"], error)
            call = next(call for message in self.provider.requests[request_start + 1]["messages"] if message.get("role") == "assistant" for call in message.get("tool_calls", []) if call.get("id") == call_id)
            self.assertEqual(call["function"]["name"], "question")
            completed = next(e["frame"] for e in a.events[event_start:] if e["frame"].get("event") == "tool.completed" and e["frame"].get("callID") == call_id)
            self.assertEqual(completed["output"]["code"], "INVALID_ARGUMENTS")
            self.assertEqual(completed["output"], error)
            provider_tool = next(m for m in self.provider.requests[request_start + 1]["messages"] if m.get("role") == "tool" and m.get("tool_call_id") == call_id)
            self.assertEqual(provider_tool["content"], "Invalid question arguments")
            self.assertFalse(any(e["frame"].get("event") == "form.created" for e in a.events[event_start:]))
            self.prompt_question(sid, "item_next_" + str(i), text="NEXT:bad-recovery")
            self.assertEqual(self.settled_history(sid, "item_next_" + str(i))["messages"][-1]["content"], "NEXT_DONE")

    def test_group04_question_permission_precedes_form_and_deny_blocks_it(self):
        permission = self.tmp / "permissions.json"
        permission.write_text(json.dumps({"projectID": "owned-form", "agentRules": [{"action": "question", "resource": "*", "effect": "ask"}]}))
        self.case["inputs"] = [{"group": 4, "permission_config": {"projectID": "owned-form", "agentRules": [{"action": "question", "resource": "*", "effect": "ask"}]}, "ask_questions": CONTINUE_QUESTION, "ask_answer": {"q0": "Yes"}, "allow": "once", "deny_rule": {"action": "question", "resource": "*", "effect": "deny"}, "forced_denied_questions": CONTINUE_QUESTION, "fresh_text": "NEXT:after-deny"}]
        unavailable_message = 'No tool named "question" is currently available. Please use a tool from the available tool list.'
        unavailable_output = {"type": "error", "code": "TOOL_UNAVAILABLE", "message": unavailable_message}
        unavailable_content = '{"error":{"type":"tool.execution","message":"No tool named \\"question\\" is currently available. Please use a tool from the available tool list."},"content":[]}'
        self.case["expected"] = [{"form_fields_after_once": CONTINUE_FIELDS, "ask_advertisement_includes_question": True, "permission_action": "question", "resources": ["*"], "source_type": "tool", "no_save_patterns": True, "form_after_once": True, "deny_advertisement_excludes_question": True, "deny_result": {"isError": True, "output": unavailable_output, "content": unavailable_content}, "no_form_or_permission_or_saved_choice": True, "ordinary_continuation": "FORM_DONE", "fresh": "NEXT_DONE"}]
        a = self.start(permission=permission)
        sid = self.create_session(a)["result"]["sessionID"]
        self.prompt_question(sid, "item_permission_once", args=CONTINUE_QUESTION)
        requests = self.wait_for(lambda: (lambda r: r["result"] if r.get("ok") and r["result"] else None)(a.send("session.permission.list", sessionID=sid, _deadline=time.monotonic() + 2)), seconds=15)
        self.record("permission.request.list", requests)
        self.assertTrue(requests)
        ask_tools = self.provider.requests[0].get("tools") or []
        self.record("ask-advertisement", ask_tools)
        self.assertIn("question", [tool["function"]["name"] for tool in ask_tools])
        request = requests[0]
        self.assertEqual(request["action"], "question")
        self.assertEqual(request["resources"], ["*"])
        self.assertEqual(request["source"]["type"], "tool")
        self.assertNotIn("save", request)
        self.assertTrue(request["source"]["id"])
        self.assertTrue(request["source"]["messageID"])
        self.assertTrue(any(e["frame"].get("event") == "permission.asked" and e["frame"].get("sessionID") == sid for e in a.events))
        self.assertFalse(self.list_forms(sid))
        self.record("permission-once", a.send("session.permission.reply", sessionID=sid, requestID=request["id"], decision="once", _deadline=time.monotonic() + 2))
        self.assertTrue(any(e["frame"].get("event") == "permission.replied" and e["frame"].get("sessionID") == sid for e in a.events))
        forms = self.pending_form(sid)
        self.assertTrue(forms)
        self.assertEqual(forms[0]["title"], "Questions")
        self.assertEqual(forms[0]["fields"], CONTINUE_FIELDS)
        self.assertFalse(self.form_send(a, "permission.saved.list", projectID="owned-form")["result"])
        self.assertEqual(forms[0]["metadata"]["tool"]["id"], request["source"]["id"])
        self.assertEqual(forms[0]["metadata"]["tool"]["messageID"], request["source"]["messageID"])
        self.assertIsNone(self.form_send(a, "session.form.reply", sessionID=sid, formID=forms[0]["id"], answer={"q0": "Yes"})["result"])
        allowed_history = self.settled_history(sid, "item_permission_once")
        self.assertIsNotNone(allowed_history)
        allowed_assistant = next(m for m in allowed_history["messages"] if m.get("role") == "assistant" and any(call.get("id") == request["source"]["id"] for call in m.get("tool_calls", [])))
        self.assertEqual(allowed_assistant["id"], request["source"]["messageID"])
        self.assertTrue(any(m.get("role") == "tool" and m.get("tool_call_id") == request["source"]["id"] for m in allowed_history["messages"]))
        denied = self.create_session(a, session_id="s_denied", permissions=[{"action": "question", "resource": "*", "effect": "deny"}])["result"]["sessionID"]
        provider_start = len(self.provider.requests)
        denied_event_start = len(a.events)
        self.prompt_question(denied, "item_permission_deny", args=CONTINUE_QUESTION)
        denied_history = self.settled_history(denied, "item_permission_deny")
        self.assertIsNotNone(denied_history)
        advertised = self.provider.requests[provider_start].get("tools") or []
        self.assertNotIn("question", [tool["function"]["name"] for tool in advertised])
        denied_tool = next(e["frame"] for e in a.events[denied_event_start:] if e["frame"].get("event") == "tool.completed" and e["frame"].get("name") == "question")
        denied_call_id = denied_tool["callID"]
        unavailable_message = 'No tool named "question" is currently available. Please use a tool from the available tool list.'
        unavailable_output = {"type": "error", "code": "TOOL_UNAVAILABLE", "message": unavailable_message}
        unavailable_content = '{"error":{"type":"tool.execution","message":"No tool named \\"question\\" is currently available. Please use a tool from the available tool list."},"content":[]}'
        durable_denial = next(m for m in denied_history["messages"] if m.get("role") == "tool" and m.get("tool_call_id") == denied_call_id)
        self.assertTrue(durable_denial["isError"])
        self.assertEqual(durable_denial["output"], unavailable_output)
        self.assertEqual(durable_denial["content"], unavailable_content)
        self.assertEqual(denied_tool["output"], durable_denial["output"])
        self.assertEqual(denied_tool["content"], durable_denial["content"])
        self.assertEqual(denied_tool["isError"], durable_denial["isError"])
        forced_call = next(call for message in self.provider.requests[provider_start + 1]["messages"] if message.get("role") == "assistant" for call in message.get("tool_calls", []) if call.get("id") == denied_call_id)
        self.assertEqual(forced_call["function"]["name"], "question")
        provider_denial = next(m for m in self.provider.requests[provider_start + 1]["messages"] if m.get("role") == "tool" and m.get("tool_call_id") == denied_call_id)
        self.assertEqual(provider_denial["content"], unavailable_content)
        self.assertEqual(denied_history["messages"][-1]["content"], "FORM_DONE")
        self.assertFalse(self.list_forms(denied))
        self.assertTrue(any(m.get("role") == "assistant" and any(call.get("id") == denied_call_id for call in m.get("tool_calls", [])) for m in denied_history["messages"]))
        self.assertFalse(a.send("session.permission.list", sessionID=denied, _deadline=time.monotonic() + 2)["result"])
        self.assertFalse(a.send("permission.request.list", _deadline=time.monotonic() + 2)["result"])
        self.assertFalse(self.form_send(a, "permission.saved.list", projectID="owned-form")["result"])
        self.assertFalse(any(e["frame"].get("sessionID") == denied and e["frame"].get("event") in ("permission.asked", "permission.replied") for e in a.events[denied_event_start:]))
        self.prompt_question(denied, "item_after_deny", text="NEXT:after-deny")
        after_deny = self.settled_history(denied, "item_after_deny")
        self.assertIsNotNone(after_deny)
        self.assertEqual(after_deny["messages"][-1]["content"], "NEXT_DONE")
        retained = next(m for m in self.provider.requests[-1]["messages"] if m.get("role") == "tool" and m.get("tool_call_id") == denied_call_id)
        self.assertEqual(retained["content"], unavailable_content)

    def test_group05_dismiss_question_cancels_without_normal_continuation(self):
        self.case["inputs"] = [{"group": 5, "questions": CONTINUE_QUESTION, "action": "cancel pending form"}]
        self.case["expected"] = [{"form_fields": CONTINUE_FIELDS, "tool": {"error": {"type": "aborted", "message": "The user dismissed this question"}, "content": []}, "no_normal_completion": True, "fresh": "NEXT_DONE"}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        self.prompt_question(sid, "item_dismiss", args=CONTINUE_QUESTION)
        forms = self.pending_form(sid); self.assertTrue(forms)
        form_id = forms[0]["id"]
        self.assertEqual(forms[0]["fields"], CONTINUE_FIELDS)
        cancel = self.form_send(a, "session.form.cancel", sessionID=sid, formID=form_id)
        self.record("dismiss-cancel", cancel)
        self.assertIsNone(cancel["result"])
        dismissal_deadline = self.last_ack_at + 15
        repeat = self.form_send(a, "session.form.reply", sessionID=sid, formID=form_id, answer={"q0": "Yes"})
        self.record("dismiss-repeat", repeat)
        self.assertFalse(repeat["ok"]); self.assertEqual(repeat["error"]["code"], "FORM_ALREADY_SETTLED")
        history = self.settled_history(sid, "item_dismiss", "interrupted", deadline=dismissal_deadline)
        self.assertIsNotNone(history)
        self.assertEqual(len(self.provider.requests), 1)
        self.assertEqual(self.form_send(a, "session.form.get", sessionID=sid, formID=form_id)["result"]["state"], {"status": "cancelled"})
        self.assertFalse(self.list_forms(sid))
        self.assertEqual(sum(1 for e in a.events if e["frame"].get("event") == "form.cancelled" and e["frame"].get("id") == form_id), 1)
        tool = next(m for m in history["messages"] if m.get("role") == "tool")
        self.assertEqual(tool["content"], json.dumps({"error": {"type": "aborted", "message": "The user dismissed this question"}, "content": []}, separators=(",", ":")))
        self.assertNotIn("FORM_DONE", [m.get("content") for m in history["messages"] if m.get("role") == "assistant"])
        self.prompt_question(sid, "item_after_dismiss", text="NEXT:after-dismiss")
        self.assertEqual(self.settled_history(sid, "item_after_dismiss")["messages"][-1]["content"], "NEXT_DONE")
        self.assertTrue(any(m.get("role") == "tool" and m.get("tool_call_id") == tool["tool_call_id"] and m.get("content") == tool["content"] for m in self.provider.requests[-1]["messages"]))

    def test_group06_interrupt_waiting_question_preserves_canonical_tool_result(self):
        self.case["inputs"] = [{"group": 6, "questions": CONTINUE_QUESTION, "action": "session.interrupt"}]
        interrupted_content = '{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}'
        self.case["expected"] = [{"form_fields": CONTINUE_FIELDS, "execution": "interrupted", "no_normal_continuation": True, "fresh": "NEXT_DONE", "tool_content": interrupted_content}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        unrelated = self.create_form(sid, "Unrelated", [{"key": "x", "type": "string"}])["result"]["id"]
        self.prompt_question(sid, "item_interrupt", args=CONTINUE_QUESTION)
        forms = self.wait_for(lambda: (lambda items: [f for f in items if f.get("metadata", {}).get("kind") == "question"] or None)(self.form_send(a, "session.form.list", sessionID=sid)["result"]))
        self.assertTrue(forms)
        question_form = forms[0]
        self.assertEqual(question_form["fields"], CONTINUE_FIELDS)
        call_id = question_form["metadata"]["tool"]["id"]
        message_id = question_form["metadata"]["tool"]["messageID"]
        interrupted = a.send("session.interrupt", sessionID=sid, awaitSettlement=True, _deadline=time.monotonic() + 2)
        self.last_ack_at = time.monotonic()
        self.record("interrupt", interrupted)
        self.assertTrue(interrupted["ok"]); self.assertEqual(interrupted["result"], {"interrupted": True})
        history = self.settled_history(sid, "item_interrupt", "interrupted")
        self.assertIsNotNone(history)
        self.assertEqual(len(self.provider.requests), 1)
        self.assertEqual(sum(1 for e in a.events if e["frame"].get("event") == "form.cancelled" and e["frame"].get("id") == question_form["id"]), 1)
        self.assertEqual(self.form_send(a, "session.form.get", sessionID=sid, formID=unrelated)["result"]["state"], {"status": "pending"})
        self.form_send(a, "session.form.cancel", sessionID=sid, formID=unrelated)
        tool = next(m for m in history["messages"] if m.get("role") == "tool")
        self.assertEqual(tool["tool_call_id"], call_id)
        self.assertEqual(tool["content"], interrupted_content)
        assistant = next(m for m in history["messages"] if m.get("role") == "assistant" and any(call.get("id") == call_id for call in m.get("tool_calls", [])))
        self.assertEqual(assistant["id"], message_id)
        self.prompt_question(sid, "item_after_interrupt", text="NEXT:after-interrupt")
        next_history = self.settled_history(sid, "item_after_interrupt")
        self.assertIsNotNone(next_history); self.assertEqual(next_history["messages"][-1]["content"], "NEXT_DONE")
        self.assertTrue(any(m.get("role") == "tool" and m.get("tool_call_id") == call_id and m.get("content") == tool["content"] for m in self.provider.requests[-1]["messages"]))

    def form_send(self, agent, op, **fields):
        began = time.monotonic()
        reply = agent.send(op, _deadline=began + 2, **fields)
        self.last_ack_at = time.monotonic()
        self.record(op, {"reply": reply, "elapsed": time.monotonic() - began})
        return reply

    def project_snapshot(self):
        root = pathlib.Path(self.__class__.project)
        snapshot = []
        for directory, dirs, files in os.walk(root, followlinks=False):
            for name in dirs + files:
                path = pathlib.Path(directory) / name
                info = path.lstat()
                item = {"path": str(path.relative_to(root)), "mode": stat.S_IFMT(info.st_mode), "size": info.st_size}
                if stat.S_ISREG(info.st_mode):
                    item["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
                if stat.S_ISLNK(info.st_mode):
                    item["symlink"] = os.readlink(path)
                snapshot.append(item)
        return sorted(snapshot, key=lambda item: item["path"])

    def create_form(self, session_id, title, fields, **extra):
        return self.record("session.form.create", self.form_send(self.agent, "session.form.create", sessionID=session_id, title=title, fields=fields, **extra))

    def test_group09_six_field_generic_form_round_trip(self):
        self.case["inputs"] = [{"group": 9, "title": "Typed form", "fields": TYPED_FIELDS, "answer": TYPED_ANSWER}]
        self.case["expected"] = [{"state": {"status": "answered", "answer": TYPED_ANSWER}, "external_url_fetched": False}]
        a = self.start()
        s = self.create_session(a)
        sid = s["result"]["sessionID"]
        f = self.create_form(sid, "Typed form", TYPED_FIELDS)
        fid = f["result"]["id"]
        self.assertEqual(f["result"]["fields"], TYPED_FIELDS)
        listed = self.record("session.form.list", self.form_send(a, "session.form.list", sessionID=sid))
        self.assertIn(fid, [x["id"] for x in listed["result"]])
        self.assertIsNone(self.record("session.form.reply", self.form_send(a, "session.form.reply", sessionID=sid, formID=fid, answer=TYPED_ANSWER))["result"])
        detail = self.record("session.form.get", self.form_send(a, "session.form.get", sessionID=sid, formID=fid))
        self.assertEqual(detail["result"]["state"], {"status": "answered", "answer": TYPED_ANSWER})
        self.assertNotIn("default", detail["result"]["state"]["answer"])

    def test_group09_metadata_is_optional_json_object(self):
        metadata = {"nested": {"nullable": None, "items": [1, "two", False]}}
        self.case["inputs"] = [{"group": 9, "metadata": metadata}, {"group": 9, "metadata": "not-an-object"}]
        self.case["expected"] = [{"created_metadata": metadata}, {"error": "INVALID_REQUEST", "no_form_or_event": True}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        created = self.form_send(a, "session.form.create", sessionID=sid, title="Metadata", fields=[{"key": "x", "type": "string"}], metadata=metadata)
        self.record("metadata-create", created)
        self.assertTrue(created["ok"]); self.assertEqual(created["result"]["metadata"], metadata)
        pending_id = created["result"]["id"]
        self.assertEqual(self.form_send(a, "session.form.get", sessionID=sid, formID=pending_id)["result"]["state"], {"status": "pending"})
        self.assertEqual([f["id"] for f in self.form_send(a, "session.form.list", sessionID=sid)["result"]], [pending_id])
        event_count = len(a.events)
        invalid = self.form_send(a, "session.form.create", sessionID=sid, title="Metadata scalar", fields=[{"key": "x", "type": "string"}], metadata="not-an-object")
        self.record("metadata-invalid", invalid)
        self.assertFalse(invalid["ok"]); self.assertEqual(invalid["error"]["code"], "INVALID_REQUEST")
        self.assertEqual([f["id"] for f in self.list_forms(sid)], [pending_id])
        self.assertEqual(self.form_send(a, "session.form.get", sessionID=sid, formID=pending_id)["result"]["state"], {"status": "pending"})
        self.assertEqual(len(a.events), event_count)

    def test_group09_option_projection_and_metadata_omission(self):
        fields = [{"key": "choice", "type": "string", "options": [{"value": "Blue", "label": "Blue", "description": "Cool"}]}]
        self.case["inputs"] = [{"group": 9, "fields": fields, "metadata": "omitted"}]
        self.case["expected"] = [{"field_option": {"value": "Blue", "label": "Blue", "description": "Cool"}, "metadata_present": False}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        created = self.create_form(sid, "Option projection", fields)
        self.assertEqual(created["result"]["fields"], fields)
        self.assertNotIn("metadata", created["result"])

    def test_group09_metadata_requires_object(self):
        valid_metadata = {"nested": [None, {"ok": True}]}
        self.case["inputs"] = [{"group": 9, "metadata": None}, {"group": 9, "metadata": ["x"]}, {"group": 9, "metadata": valid_metadata}]
        self.case["expected"] = [{"invalid": "INVALID_REQUEST"}, {"invalid": "INVALID_REQUEST"}, {"valid": valid_metadata}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        for metadata in (None, ["x"]):
            reply = self.record("metadata-shape", self.form_send(a, "session.form.create", sessionID=sid, title="Metadata", fields=[{"key": "x", "type": "string"}], metadata=metadata))
            self.assertFalse(reply["ok"]); self.assertEqual(reply["error"]["code"], "INVALID_REQUEST")
        valid = self.form_send(a, "session.form.create", sessionID=sid, title="Metadata", fields=[{"key": "x", "type": "string"}], metadata=valid_metadata)
        self.assertTrue(valid["ok"]); self.assertEqual(valid["result"]["metadata"], valid_metadata)

    def test_group10_invalid_definitions_are_rejected_without_creation(self):
        cases = [
            ([{"key": "x", "type": "string"}, {"key": "x", "type": "string"}], "Duplicate form field key: x"),
            ([{"key": "b", "type": "string", "when": [{"key": "a", "op": "eq", "value": "x"}]}], "Form field condition must reference an earlier field: b -> a"),
            ([{"key": "b", "type": "string", "when": [{"key": "a", "op": "eq", "value": "x"}]}, {"key": "a", "type": "string"}], "Form field condition must reference an earlier field: b -> a"),
            ([{"key": "a", "type": "string"}, {"key": "b", "type": "string", "when": [{"key": "b", "op": "eq", "value": "x"}]}], "Form field condition must reference an earlier field: b -> b"),
            ([{"key": "a", "type": "external", "url": "https://example.invalid"}, {"key": "b", "type": "string", "when": [{"key": "a", "op": "eq", "value": "x"}]}], "Form field condition must reference an earlier field: b -> a"),
            ([{"key": "a", "type": "boolean"}, {"key": "b", "type": "string", "when": [{"key": "a", "op": "eq", "value": "yes"}]}], "Form field condition value must be a boolean: b -> a"),
            ([{"key": "a", "type": "number"}, {"key": "b", "type": "string", "when": [{"key": "a", "op": "eq", "value": "1"}]}], "Form field condition value must be a number: b -> a"),
            ([{"key": "a", "type": "integer"}, {"key": "b", "type": "string", "when": [{"key": "a", "op": "eq", "value": "1"}]}], "Form field condition value must be a number: b -> a"),
            ([{"key": "a", "type": "string"}, {"key": "b", "type": "string", "when": [{"key": "a", "op": "eq", "value": 1}]}], "Form field condition value must be a string: b -> a"),
            ([{"key": "a", "type": "multiselect", "options": [{"value": "A", "label": "A"}]}, {"key": "b", "type": "string", "when": [{"key": "a", "op": "eq", "value": 1}]}], "Form field condition value must be a string: b -> a"),
            ([{"key": "a", "type": "string", "options": [{"value": "A", "label": "A"}]}, {"key": "b", "type": "string", "when": [{"key": "a", "op": "eq", "value": "B"}]}], "Form field condition value must be one of the field's options: b -> a"),
        ]
        self.case["inputs"] = [{"group": 10, "definitions": cases}]
        self.case["expected"] = [{"code": "INVALID_FORM", "messages": [m for _, m in cases]}]
        a = self.start()
        s = self.create_session(a)
        sid = s["result"]["sessionID"]
        for fields, message in cases:
            before = len(a.events)
            reply = self.create_form(sid, "Invalid", fields)
            self.assertFalse(reply["ok"])
            self.assertEqual(reply["error"]["code"], "INVALID_FORM")
            self.assertEqual(reply["error"]["message"], message)
            self.assertEqual(len(a.events), before)

    def test_group11_invalid_answers_remain_pending_then_correct(self):
        cases = [
            ({"ratio": 0.5, "count": 3, "enabled": False, "tags": ["alpha", "alpha"], "ack": True}, "Missing required form field: name"), ({**TYPED_ANSWER, "name": "A"}, "Form field is too short: name"),
            ({**TYPED_ANSWER, "name": "ABCDE"}, "Form field is too long: name"), ({**TYPED_ANSWER, "name": "ab"}, "Form field does not match pattern: name"),
            ({**TYPED_ANSWER, "ratio": "1"}, "Expected number for form field: ratio"),
            ({**TYPED_ANSWER, "ratio": 0.4}, "Form field is too small: ratio"),
            ({**TYPED_ANSWER, "ratio": 1.6}, "Form field is too large: ratio"),
            ({**TYPED_ANSWER, "count": 1.5}, "Expected integer for form field: count"),
            ({**TYPED_ANSWER, "enabled": "false"}, "Expected boolean for form field: enabled"),
            ({**TYPED_ANSWER, "tags": "alpha"}, "Expected string array for form field: tags"),
            ({**TYPED_ANSWER, "tags": []}, "Missing required form field: tags"),
            ({**TYPED_ANSWER, "tags": ["alpha", "beta", "alpha"]}, "Too many selections for form field: tags"),
            ({**TYPED_ANSWER, "tags": ["other"]}, "Invalid option for form field: tags"),
            ({k: v for k, v in TYPED_ANSWER.items() if k != "ack"}, "External form field must be acknowledged: ack"),
            ({**TYPED_ANSWER, "ack": False}, "External form field must be acknowledged: ack"),
            ({**TYPED_ANSWER, "extra": True}, "Unknown form field: extra"),
        ]
        extras = [
            ([{"key": "choice", "type": "string", "options": [{"value": "A", "label": "A"}]}], {"choice": "B"}, "Invalid option for form field: choice", False),
            ([{"key": "choice", "type": "string", "options": [{"value": "A", "label": "A"}], "custom": True}], {"choice": "B"}, None, True),
            ([{"key": "tags", "type": "multiselect", "options": [{"value": "A", "label": "A"}, {"value": "B", "label": "B"}], "minItems": 2}], {"tags": ["A"]}, "Too few selections for form field: tags", False),
            ([{"key": "count", "type": "integer"}], {"count": 100000000000000000000}, None, True),
        ]
        self.case["inputs"] = [{"group": 11, "fields": TYPED_FIELDS, "invalid_answers": cases, "valid_answer": TYPED_ANSWER, "edge_answers": extras}]
        self.case["expected"] = [{"code": "INVALID_ANSWER", "messages": [m for _, m in cases], "pending_after_each": True, "then_answered": TYPED_ANSWER, "edge_results": [message if message else "success" for _, _, message, _ in extras]}]
        a = self.start()
        sid = self.create_session(a)["result"]["sessionID"]
        fid = self.create_form(sid, "Typed", TYPED_FIELDS)["result"]["id"]
        for answer, message in cases:
            event_count = len(a.events)
            reply = self.record("invalid-answer", self.form_send(a, "session.form.reply", sessionID=sid, formID=fid, answer=answer))
            self.assertFalse(reply["ok"])
            self.assertEqual(reply["error"]["code"], "INVALID_ANSWER")
            self.assertEqual(reply["error"]["message"], message)
            self.assertEqual(len(a.events), event_count)
            self.assertEqual(self.form_send(a, "session.form.get", sessionID=sid, formID=fid)["result"]["state"], {"status": "pending"})
        self.form_send(a, "session.form.reply", sessionID=sid, formID=fid, answer=TYPED_ANSWER)
        self.assertEqual(self.form_send(a, "session.form.get", sessionID=sid, formID=fid)["result"]["state"], {"status": "answered", "answer": TYPED_ANSWER})
        for fields, answer, message, valid in extras:
            extra_id = self.create_form(sid, "Option edge", fields)["result"]["id"]
            result = self.record("option-edge", self.form_send(a, "session.form.reply", sessionID=sid, formID=extra_id, answer=answer))
            self.assertEqual(result["ok"], valid)
            if message:
                self.assertEqual(result["error"]["code"], "INVALID_ANSWER")
                self.assertEqual(result["error"]["message"], message)
            else:
                self.assertTrue(result["ok"])

    def test_group12_conditions_and_inactive_answers(self):
        fields = [{"key": "gate", "type": "boolean"}, {"key": "tags", "type": "multiselect", "options": [{"value": "A", "label": "A"}]}, {"key": "detail", "type": "string", "required": True, "when": [{"key": "gate", "op": "eq", "value": True}, {"key": "tags", "op": "eq", "value": "A"}]}, {"key": "other", "type": "string", "required": True, "when": [{"key": "gate", "op": "neq", "value": True}]}, {"key": "cascade", "type": "string", "required": True, "when": [{"key": "detail", "op": "neq", "value": "x"}]}]
        self.case["inputs"] = [{"group": 12, "fields": fields, "answers": [{}, {"gate": False}, {"gate": False, "other": "ok"}, {"gate": True, "tags": ["A"], "detail": "x"}, {"gate": True, "tags": ["A"], "detail": "y"}, {"gate": True, "tags": ["A"], "detail": "y", "cascade": "ok"}, {"gate": True, "tags": ["A"], "detail": "x", "cascade": "bad"}]}]
        self.case["expected"] = [{"success": [{}, {"gate": False, "other": "ok"}, {"gate": True, "tags": ["A"], "detail": "x"}, {"gate": True, "tags": ["A"], "detail": "y", "cascade": "ok"}], "errors": ["Missing required form field: other", "Missing required form field: cascade", "Form field is not active: cascade"]}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        for answer in self.case["inputs"][0]["answers"]:
            fid = self.create_form(sid, "Conditions", fields)["result"]["id"]
            event_count = len(a.events)
            reply = self.record("condition-answer", self.form_send(a, "session.form.reply", sessionID=sid, formID=fid, answer=answer))
            index = self.case["inputs"][0]["answers"].index(answer)
            messages = {1: "Missing required form field: other", 4: "Missing required form field: cascade", 6: "Form field is not active: cascade"}
            self.assertEqual(reply["ok"], index not in messages)
            if index in messages:
                self.assertFalse(reply["ok"])
                self.assertEqual(reply["error"]["code"], "INVALID_ANSWER")
                self.assertEqual(reply["error"]["message"], messages[index])
                self.assertEqual(len(a.events), event_count)

    def test_group13_scalar_formats_and_utf16(self):
        cases = [("email", "a@b", "a@b.test", "Expected email for form field: x"), ("uri", "relative/path", "https://example.invalid/a", "Expected URI for form field: x"), ("date", "2023-02-29", "2024-02-29", "Expected date for form field: x"), ("date-time", "not-a-date", "2024-02-29T12:00:00+02:00", "Expected date-time for form field: x")]
        vectors = [("format", {"key": "x", "type": "string", "format": fmt}, invalid, valid, message) for fmt, invalid, valid, message in cases]
        vectors += [("regex", {"key": "x", "type": "string", "pattern": pattern}, invalid, valid, msg) for pattern, invalid, valid, msg in [("(?<=A)B", "AC", "xABy", "Form field does not match pattern: x"), ("[", "anything", None, "Form field has invalid pattern: x")]]
        vectors += [("length", {"key": "x", "type": "string", "maxLength": 2}, "🙂a", "🙂", "Form field is too long: x")]
        large_integer = ([{"key": "x", "type": "integer"}], 100000000000000000000)
        self.case["inputs"] = [{"group": 13, "formats": cases, "vectors": vectors, "large_integer": large_integer}]
        self.case["expected"] = [{"invalid_messages": [m for _, _, _, m in cases] + ["Form field does not match pattern: x", "Form field has invalid pattern: x", "Form field is too long: x"], "large_integer": large_integer[1]}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        for _, field, invalid, valid, message in vectors:
            fid = self.create_form(sid, "Scalar", [field])["result"]["id"]
            bad = self.record("scalar-invalid", self.form_send(a, "session.form.reply", sessionID=sid, formID=fid, answer={"x": invalid}))
            self.assertFalse(bad["ok"]); self.assertEqual(bad["error"]["message"], message)
            self.assertEqual(self.form_send(a, "session.form.get", sessionID=sid, formID=fid)["result"]["state"], {"status": "pending"})
            if valid is None:
                self.assertIsNone(self.form_send(a, "session.form.cancel", sessionID=sid, formID=fid)["result"])
            else:
                self.form_send(a, "session.form.reply", sessionID=sid, formID=fid, answer={"x": valid})
        fields, value = large_integer
        fid = self.create_form(sid, "Large integer", fields)["result"]["id"]
        self.assertTrue(self.form_send(a, "session.form.reply", sessionID=sid, formID=fid, answer={"x": value})["ok"])

    def test_group08_simultaneous_forms_are_independent(self):
        self.case["inputs"] = [{"group": 8, "sessions": 2, "questions": CONTINUE_QUESTION, "answer": {"q0": "Yes"}, "other": "cancel"}]
        self.case["expected"] = [{"form_fields": CONTINUE_FIELDS, "first": "answered", "second": "cancelled", "no_cross_settlement": True}]
        a = self.start(max_sessions=2)
        sessions = [self.create_session(a, session_id="s_independent_" + str(i))["result"]["sessionID"] for i in range(2)]
        items = ["item_independent_0", "item_independent_1"]
        for session_id, item_id in zip(sessions, items):
            self.prompt_question(session_id, item_id, args=CONTINUE_QUESTION)
        forms = [self.wait_for(lambda s=s: (lambda r: r["result"][0] if r.get("ok") and r["result"] else None)(self.form_send(a, "session.form.list", sessionID=s))) for s in sessions]
        self.assertTrue(all(forms))
        self.assertTrue(all(form["fields"] == CONTINUE_FIELDS for form in forms))
        form_ids = [x["id"] for x in forms]
        self.form_send(a, "session.form.reply", sessionID=sessions[0], formID=form_ids[0], answer={"q0": "Yes"})
        answer_deadline = self.last_ack_at + 15
        self.form_send(a, "session.form.cancel", sessionID=sessions[1], formID=form_ids[1])
        cancel_deadline = self.last_ack_at + 15
        states = [self.form_send(a, "session.form.get", sessionID=s, formID=f)["result"]["state"]["status"] for s, f in zip(sessions, form_ids)]
        self.case["observations"]["terminal_states"] = states
        self.__class__.save_manifest()
        self.assertEqual(states, ["answered", "cancelled"])
        self.assertIsNotNone(self.settled_history(sessions[0], items[0], deadline=answer_deadline))
        self.assertIsNotNone(self.settled_history(sessions[1], items[1], "interrupted", deadline=cancel_deadline))

    def test_group05_generic_cancel_and_repeated_settlement(self):
        self.case["inputs"] = [{"group": 5, "fields": [{"key": "x", "type": "string"}], "answer": {"x": "ok"}}]
        self.case["expected"] = [{"cancelled": {"status": "cancelled"}, "repeated": "FORM_ALREADY_SETTLED", "unlisted": True}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        fid = self.create_form(sid, "Cancel", [{"key": "x", "type": "string"}])["result"]["id"]
        self.assertIsNone(self.form_send(a, "session.form.cancel", sessionID=sid, formID=fid)["result"])
        detail = self.form_send(a, "session.form.get", sessionID=sid, formID=fid)
        self.record("cancelled-detail", detail)
        self.assertEqual(detail["result"]["state"], {"status": "cancelled"})
        repeated = self.form_send(a, "session.form.reply", sessionID=sid, formID=fid, answer={"x": "ok"})
        self.record("settle-again", repeated)
        self.assertFalse(repeated["ok"]); self.assertEqual(repeated["error"]["code"], "FORM_ALREADY_SETTLED")
        self.assertNotIn(fid, [f["id"] for f in self.form_send(a, "form.list")["result"]])

    def test_group07_restart_removes_forms_and_terminal_is_unlisted(self):
        self.case["inputs"] = [{"group": 7, "questions": CONTINUE_QUESTION, "action": "close while waiting; restart same database"}]
        self.case["expected"] = [{"form_fields": CONTINUE_FIELDS, "close": "observed", "restart": "FORM_NOT_FOUND", "closed_detail_requested": False}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        self.prompt_question(sid, "item_close", args=CONTINUE_QUESTION)
        forms = self.pending_form(sid); self.assertTrue(forms)
        fid = forms[0]["id"]
        self.assertEqual(forms[0]["fields"], CONTINUE_FIELDS)
        try:
            close = a.close()
        except Exception as exc:
            close = {"exception": type(exc).__name__, "message": str(exc)}
        self.case["observations"]["waiting_close"] = close
        self.__class__.save_manifest()
        if not self.close_ok(close):
            self.cleanup_failures.append("waiting Agent close did not meet the natural close contract")
            return
        self.agent = None
        command = [self.__class__.bin, "agent", "--db", str(self.db), "--directory", self.__class__.project, "--base-url", self.provider.url, "--model", "local-form", "--bun", self.__class__.bun, "--host", self.__class__.host, "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", "question", "--max-active-sessions", "2", "--max-steps", "4", "--timeout-ms", "5000"]
        self.__class__.manifest["profiles"].append({"case": self.case["id"] + "-restart", "argv": command, "provider_url": self.provider.url, "database": str(self.db), "permission_config": None})
        self.__class__.save_manifest()
        a = Agent(command, self.__class__.artifacts, self.case["id"] + "-restart"); self.agent = a; a.start()
        result = self.form_send(a, "session.form.get", sessionID=sid, formID=fid)
        self.record("restart-old-form", result)
        self.case["observations"]["restart_outcome"] = result
        self.__class__.save_manifest()
        self.assertFalse(result["ok"]); self.assertEqual(result["error"]["code"], "FORM_NOT_FOUND")

    def test_group10_generic_contract_rejects_empty_fields_and_duplicate_id(self):
        self.case["inputs"] = [{"group": 10, "empty_fields": [], "duplicate_form_id": "frm_contract_duplicate"}]
        self.case["expected"] = [{"empty": "INVALID_FORM", "duplicate": "FORM_ALREADY_EXISTS"}]
        a = self.start(); sid = self.create_session(a)["result"]["sessionID"]
        empty = self.form_send(a, "session.form.create", sessionID=sid, title="Empty", fields=[])
        self.record("empty-definition", empty)
        self.assertFalse(empty["ok"]); self.assertEqual(empty["error"]["code"], "INVALID_FORM")
        first = self.form_send(a, "session.form.create", sessionID=sid, formID="frm_contract_duplicate", title="Duplicate", fields=[{"key": "x", "type": "string"}])
        second = self.form_send(a, "session.form.create", sessionID=sid, formID="frm_contract_duplicate", title="Duplicate", fields=[{"key": "x", "type": "string"}])
        self.record("duplicate-id", second)
        self.assertTrue(first["ok"]); self.assertFalse(second["ok"]); self.assertEqual(second["error"]["code"], "FORM_ALREADY_EXISTS")


if __name__ == "__main__":
    unittest.main()
