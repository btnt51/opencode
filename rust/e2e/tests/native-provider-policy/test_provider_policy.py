"""Public JSONL coverage for provider environment policy."""

from __future__ import annotations

import hashlib
import http.server
import importlib.util
import json
import os
import threading
import time
import unittest
import uuid
from pathlib import Path


SYNTHETIC_KEY = "owned-provider-policy-synthetic"
ASSISTANT_TEXT = "PROVIDER_ALLOWED"
FAILURE = {"type": "provider.no-route", "message": "Model unavailable: native/policy-model"}


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_provider_policy_transport", transport)
    if spec is None or spec.loader is None:
        raise RuntimeError("approved public Agent transport is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Agent


class _Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.lock = threading.Lock()
        self.accepts = 0
        self.requests = []
        self.active_handlers = 0
        super().__init__(("127.0.0.1", 0), _Handler)

    def get_request(self):
        connection, address = super().get_request()
        with self.lock:
            self.accepts += 1
        return connection, address


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        with self.server.lock:
            self.server.active_handlers += 1
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            # Retain only sanitized fields; never persist the Authorization value.
            observation = {
                "path": self.path,
                "model": body.get("model"),
                "messageRoles": [item.get("role") for item in body.get("messages", [])],
                "authorizationMatchesSynthetic": self.headers.get("Authorization") == "Bearer " + SYNTHETIC_KEY,
            }
            with self.server.lock:
                self.server.requests.append(observation)
            chunk = {
                "id": "provider-policy-fixture",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": body.get("model", "policy-model"),
                "choices": [{"index": 0, "delta": {"role": "assistant", "content": ASSISTANT_TEXT}, "finish_reason": "stop"}],
            }
            stream = b"data: " + json.dumps(chunk).encode() + b"\n\n" + b"data: [DONE]\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(stream)))
            self.end_headers()
            self.wfile.write(stream)
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1


class NativeProviderPolicyTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_PROVIDER_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_PROVIDER_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_PROVIDER_RUST_BIN"]
        self.bun = os.environ["ROOT_PROVIDER_BUN"]
        self.host = os.environ["ROOT_PROVIDER_HOST"]
        self.token = uuid.uuid4().hex
        self.database_root = self.artifacts / ("provider-policy-" + self.token)
        self.database_root.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifacts / "provider-policy-evidence.json"
        self.observed = {
            "syntheticEnvironmentMatches": os.environ.get("OPENROUTER_API_KEY") == SYNTHETIC_KEY,
            "fixtureBefore": self._fixture_state(),
            "cases": {},
            "provider": {"accepts": [], "requests": []},
            "cleanup": [],
        }
        self.addCleanup(self._save)
        self._save()
        self.provider = _Provider()
        self.provider_state = {"started": False}
        self.addCleanup(self._close_provider_socket)
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.addCleanup(self._join_provider_thread)
        self.addCleanup(self._shutdown_provider)
        self.provider_thread.start()
        self.provider_state["started"] = True
        self.observed["provider"]["port"] = self.provider.server_address[1]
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

    def _argv(self, policy, name, database=None):
        argv = [
            self.binary, "agent", "--db", str(database or (self.database_root / f"{name}.db")), "--directory", str(self.root),
            "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1", "--model", "policy-model",
            "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--tool-policy", "none",
            "--allow-provider-env", "OPENROUTER_API_KEY",
        ]
        if policy is not None:
            argv.extend(["--provider-policy", policy])
        return argv

    def _register_agent(self, policy, name, database=None):
        Agent = _load_agent()
        agent = Agent(self._argv(policy, name, database), self.artifacts, name + "-" + self.token)
        state = {"receipt": None, "name": name}
        self.addCleanup(self._cleanup_agent, agent, state)
        return agent, state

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

    def _sanitized_agent_receipt(self, receipt):
        return {
            "replyOk": bool(receipt.get("reply", {}).get("ok")),
            "exit": receipt.get("exit"),
            "elapsed": receipt.get("elapsed"),
            "fallback": receipt.get("fallback") is not None,
            "errorCount": len(receipt.get("errors", [])),
            "reaped": bool(receipt.get("reaped")),
            "readerStopped": bool(receipt.get("readerStopped")),
            "stdinClosed": bool(receipt.get("stdinClosed")),
            "stdoutClosed": bool(receipt.get("stdoutClosed")),
        }

    def _close_agent(self, agent, state):
        if state["receipt"] is not None:
            return
        failures = []
        try:
            receipt = agent.close()
        except BaseException as error:
            receipt = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__}")
        state["receipt"] = receipt
        self.observed["cleanup"].append({"agent": state["name"], "receipt": self._sanitized_agent_receipt(receipt)})
        failures.extend(self._agent_receipt_failures(receipt))
        try:
            self._save()
        except BaseException as error:
            failures.append(f"Agent cleanup evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _cleanup_agent(self, agent, state):
        self._close_agent(agent, state)

    def _provider_snapshot(self):
        with self.provider.lock:
            return {"accepts": self.provider.accepts, "requests": list(self.provider.requests), "activeHandlers": self.provider.active_handlers}

    def _wait_handlers_idle(self, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._provider_snapshot()["activeHandlers"] == 0:
                return True
            time.sleep(0.02)
        return self._provider_snapshot()["activeHandlers"] == 0

    def _cleanup_server_part(self, label, action):
        outcome = {"part": label, "ok": True}
        try:
            action()
        except BaseException as error:
            outcome.update({"ok": False, "error": type(error).__name__})
        self.observed["cleanup"].append(outcome)
        failures = [] if outcome["ok"] else [f"{label} failed: {outcome['error']}"]
        try:
            self._save()
        except BaseException as error:
            failures.append(f"{label} evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _shutdown_provider(self):
        if self.provider_state["started"]:
            self._cleanup_server_part("provider.shutdown", self.provider.shutdown)

    def _join_provider_thread(self):
        def join():
            self.provider_thread.join(timeout=10)
            if self.provider_thread.is_alive() or not self._wait_handlers_idle(10):
                raise RuntimeError("provider listener or handler remains active")
        self._cleanup_server_part("provider.join", join)

    def _close_provider_socket(self):
        self._cleanup_server_part("provider.socket-close", self.provider.server_close)

    def _send(self, agent, case, operation, fields=None, deadline=None):
        request_fields = fields or {}
        try:
            reply = agent.send(operation, _deadline=deadline, **request_fields)
        except BaseException as error:
            reply = {"transportError": type(error).__name__}
            case.setdefault("operations", []).append({"operation": operation, "fields": request_fields, "reply": reply})
            try:
                self._save()
            except BaseException as capture_error:
                case.setdefault("captureErrors", []).append(type(capture_error).__name__)
            raise
        case.setdefault("operations", []).append({"operation": operation, "fields": request_fields, "reply": reply})
        self._save()
        return reply

    def _history(self, agent, case, session):
        reply = self._send(agent, case, "session.history", {"sessionID": session})
        history = reply.get("result") if reply.get("ok") else None
        case.setdefault("historyReplies", []).append(reply)
        case["history"] = history
        self._save()
        return reply, history

    def _public_event_names(self, agent):
        return [entry["frame"].get("event") for entry in agent.frames if entry["frame"].get("event")]

    def _run_enabled(self, label, policy):
        case = {"policy": policy if policy is not None else "omitted", "operations": [], "historyReplies": []}
        self.observed["cases"][label] = case
        self._save()
        agent, state = self._register_agent(policy, "provider-" + label)
        agent.start()
        session = "provider-" + label + "-" + self.token
        before = self._provider_snapshot()
        created = self._send(agent, case, "session.create", {"sessionID": session})
        prompted = self._send(agent, case, "session.prompt", {"sessionID": session, "itemID": "item-" + label + "-" + self.token, "text": "provider policy", "resume": False})
        resumed = self._send(agent, case, "session.resume", {"sessionID": session})
        deadline = time.monotonic() + 20
        history_reply = None
        history = None
        while time.monotonic() < deadline:
            history_reply, history = self._history(agent, case, session)
            if history is not None and any(message.get("role") == "assistant" and message.get("content") == ASSISTANT_TEXT for message in history.get("messages", [])):
                break
            time.sleep(0.05)
        case["providerHandlersIdle"] = self._wait_handlers_idle()
        after = self._provider_snapshot()
        case.update({"sessionID": session, "created": created, "prompted": prompted, "resumed": resumed, "historyReply": history_reply, "history": history, "providerBefore": before, "providerAfter": after})
        self._save()
        self._close_agent(agent, state)
        case["providerHandlersIdleAfterClose"] = self._wait_handlers_idle()
        case["providerAfterClose"] = self._provider_snapshot()
        self._save()
        return case

    def _run_disabled(self):
        case = {"policy": "disabled", "operations": [], "historyReplies": []}
        self.observed["cases"]["disabled"] = case
        self._save()
        database = self.database_root / "provider-disabled.db"
        session = "provider-disabled-" + self.token
        prompt_text = "provider policy"
        before = self._provider_snapshot()
        agent, state = self._register_agent("disabled", "provider-disabled-first", database)
        agent.start()
        created = self._send(agent, case, "session.create", {"sessionID": session})
        prompted = self._send(agent, case, "session.prompt", {"sessionID": session, "itemID": "item-disabled-" + self.token, "text": prompt_text, "resume": False})
        resumed = self._send(agent, case, "session.resume", {"sessionID": session})
        history_reply, history = self._history(agent, case, session)
        case.update({"sessionID": session, "promptText": prompt_text, "created": created, "prompted": prompted, "resumed": resumed, "historyReply": history_reply, "history": history, "providerBefore": before, "retryScheduledEvents": self._public_event_names(agent).count("retry.scheduled")})
        self._save()
        self._close_agent(agent, state)
        case["providerAfterFirstClose"] = self._provider_snapshot()
        case["providerDeltas"] = {
            "firstLifetime": {
                "accepts": case["providerAfterFirstClose"]["accepts"] - before["accepts"],
                "requests": len(case["providerAfterFirstClose"]["requests"]) - len(before["requests"]),
            }
        }

        reopened, reopened_state = self._register_agent("disabled", "provider-disabled-reopened", database)
        reopened.start()
        reopened_history_reply, reopened_history = self._history(reopened, case, session)
        case.update({"reopenedHistoryReply": reopened_history_reply, "reopenedHistory": reopened_history, "reopenedRetryScheduledEvents": self._public_event_names(reopened).count("retry.scheduled")})
        self._save()
        self._close_agent(reopened, reopened_state)
        case["providerAfterReopenClose"] = self._provider_snapshot()
        case["providerDeltas"]["reopenLifetime"] = {
            "accepts": case["providerAfterReopenClose"]["accepts"] - case["providerAfterFirstClose"]["accepts"],
            "requests": len(case["providerAfterReopenClose"]["requests"]) - len(case["providerAfterFirstClose"]["requests"]),
        }
        self._save()
        return case

    def test_configured_omitted_and_disabled_provider_policy(self):
        configured = self._run_enabled("configured", "configured")
        omitted = self._run_enabled("omitted", None)
        disabled = self._run_disabled()
        fixture_after = self._fixture_state()
        self.observed["fixtureAfter"] = fixture_after
        self.observed["provider"]["final"] = self._provider_snapshot()
        self._save()

        self.assertTrue(self.observed["syntheticEnvironmentMatches"])
        for case in (configured, omitted):
            self.assertTrue(case["created"].get("ok"))
            self.assertTrue(case["prompted"].get("ok"))
            self.assertTrue(case["resumed"].get("ok"))
            self.assertIn("result", case["resumed"])
            self.assertIsNone(case["resumed"]["result"])
            history = case["history"]
            self.assertIsNotNone(history)
            self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == ASSISTANT_TEXT for message in history.get("messages", [])))
            before = case["providerBefore"]
            after = case["providerAfter"]
            self.assertEqual(after["accepts"] - before["accepts"], 1)
            self.assertEqual(len(after["requests"]) - len(before["requests"]), 1)
            self.assertTrue(case["providerHandlersIdle"])
            self.assertTrue(case["providerHandlersIdleAfterClose"])
            request = after["requests"][-1]
            self.assertEqual(request["path"], "/v1/chat/completions")
            self.assertTrue(request["authorizationMatchesSynthetic"])
            self.assertEqual(case["providerAfterClose"]["accepts"], after["accepts"])
            self.assertEqual(case["providerAfterClose"]["requests"], after["requests"])
        self.assertTrue(configured["providerAfter"]["requests"][-1]["authorizationMatchesSynthetic"])
        self.assertTrue(omitted["providerAfter"]["requests"][-1]["authorizationMatchesSynthetic"])

        self.assertTrue(disabled["created"].get("ok"))
        self.assertTrue(disabled["prompted"].get("ok"))
        self.assertFalse(disabled["resumed"].get("ok"))
        self.assertEqual(disabled["resumed"].get("error", {}).get("code"), "PROVIDER_DISABLED")
        history = disabled["history"]
        self.assertIsNotNone(history)
        self.assertEqual(history.get("lastExecution", {}).get("error"), FAILURE)
        self.assertEqual(history.get("lastExecution", {}).get("status"), "failed")
        messages = history.get("messages", [])
        self.assertEqual([message.get("role") for message in messages], ["user"])
        self.assertEqual(messages[0].get("content"), disabled["promptText"])
        self.assertEqual(disabled["retryScheduledEvents"], 0)
        self.assertTrue(disabled["reopenedHistoryReply"].get("ok"))
        reopened_history = disabled["reopenedHistory"]
        self.assertIsNotNone(reopened_history)
        self.assertEqual(reopened_history.get("lastExecution", {}).get("error"), FAILURE)
        self.assertEqual(reopened_history.get("lastExecution", {}).get("status"), "failed")
        reopened_messages = reopened_history.get("messages", [])
        self.assertEqual([message.get("role") for message in reopened_messages], ["user"])
        self.assertEqual(reopened_messages[0].get("content"), disabled["promptText"])
        self.assertEqual(disabled["reopenedRetryScheduledEvents"], 0)
        for snapshot in (disabled["providerAfterFirstClose"], disabled["providerAfterReopenClose"]):
            self.assertEqual(snapshot["accepts"], disabled["providerBefore"]["accepts"])
            self.assertEqual(snapshot["requests"], disabled["providerBefore"]["requests"])
        self.assertEqual(disabled["providerDeltas"]["firstLifetime"], {"accepts": 0, "requests": 0})
        self.assertEqual(disabled["providerDeltas"]["reopenLifetime"], {"accepts": 0, "requests": 0})
        self.assertEqual(fixture_after, self.observed["fixtureBefore"])


if __name__ == "__main__":
    unittest.main()
