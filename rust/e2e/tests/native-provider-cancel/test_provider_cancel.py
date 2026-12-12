"""Public JSONL coverage for cancelling an open provider stream."""

from __future__ import annotations

import hashlib
import http.server
import importlib.util
import json
import os
import select
import socket
import threading
import time
import unittest
import uuid
from pathlib import Path


FIRST_TEXT = "PROVIDER_FIRST"
NEXT_TEXT = "PROVIDER_NEXT_DONE"


def _load_agent():
    transport = Path(__file__).parents[1] / "native-search" / "test_search.py"
    spec = importlib.util.spec_from_file_location("approved_native_provider_cancel_transport", transport)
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
        self.requests = []
        self.accepts = 0
        self.active_handlers = 0
        self.first_delta_flushed = threading.Event()
        self.first_connection_closed = threading.Event()
        self.release_gate = threading.Event()
        self.witness = None
        super().__init__(("127.0.0.1", 0), _Handler)

    def get_request(self):
        connection, address = super().get_request()
        with self.lock:
            self.accepts += 1
        return connection, address

    def record_witness(self, kind):
        with self.lock:
            if self.witness is None:
                self.witness = {"kind": kind, "atMonotonic": time.monotonic(), "requestCount": len(self.requests), "gateOpen": self.release_gate.is_set()}
        self.first_connection_closed.set()


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def do_POST(self):
        with self.server.lock:
            self.server.active_handlers += 1
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            with self.server.lock:
                self.server.requests.append({"path": self.path, "model": body.get("model"), "messageRoles": [item.get("role") for item in body.get("messages", [])], "messages": body.get("messages", [])})
                request_number = len(self.server.requests)
            if request_number == 1:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                chunk = {"id": "provider-cancel-first", "object": "chat.completion.chunk", "created": 1, "model": body.get("model", "policy-model"), "choices": [{"index": 0, "delta": {"role": "assistant", "content": FIRST_TEXT}, "finish_reason": None}]}
                data = b"data: " + json.dumps(chunk).encode() + b"\n\n"
                self.wfile.write(f"{len(data):X}\r\n".encode() + data + b"\r\n")
                self.wfile.flush()
                self.server.first_delta_flushed.set()
                self._wait_for_client_close_or_cleanup()
                return
            delta = {"id": "provider-cancel-next", "object": "chat.completion.chunk", "created": 1, "model": body.get("model", "policy-model"), "choices": [{"index": 0, "delta": {"role": "assistant", "content": NEXT_TEXT}, "finish_reason": None}]}
            terminal = {"id": "provider-cancel-next", "object": "chat.completion.chunk", "created": 1, "model": body.get("model", "policy-model"), "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
            wire = b"data: " + json.dumps(delta).encode() + b"\n\n" + b"data: " + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(wire)))
            self.end_headers()
            self.wfile.write(wire)
            self.wfile.flush()
        finally:
            with self.server.lock:
                self.server.active_handlers -= 1

    def _wait_for_client_close_or_cleanup(self):
        while not self.server.release_gate.is_set():
            try:
                readable, _, exceptional = select.select([self.connection], [], [self.connection], 0.05)
            except ConnectionResetError:
                self.server.record_witness("reset")
                return
            except OSError:
                self.server.record_witness("unexpected-error")
                return
            if exceptional:
                self.server.record_witness("unexpected-error")
                return
            if not readable:
                continue
            try:
                pending = self.connection.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
            except BlockingIOError:
                continue
            except ConnectionResetError:
                self.server.record_witness("reset")
                return
            except OSError:
                self.server.record_witness("unexpected-error")
                return
            if not pending:
                self.server.record_witness("eof")
                return
        try:
            terminal = {"id": "provider-cancel-cleanup", "object": "chat.completion.chunk", "created": 1, "model": "policy-model", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
            data = b"data: " + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n"
            self.wfile.write(f"{len(data):X}\r\n".encode() + data + b"\r\n0\r\n\r\n")
            self.wfile.flush()
        except OSError:
            return


class NativeProviderCancelTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.root = Path(os.environ["ROOT_PROVIDER_CANCEL_PROJECT_DIR"]).resolve()
        self.artifacts = Path(os.environ["ROOT_PROVIDER_CANCEL_ARTIFACT_DIR"]).resolve()
        self.binary = os.environ["ROOT_PROVIDER_CANCEL_RUST_BIN"]
        self.bun = os.environ["ROOT_PROVIDER_CANCEL_BUN"]
        self.host = os.environ["ROOT_PROVIDER_CANCEL_HOST"]
        self.token = uuid.uuid4().hex
        self.database_root = self.artifacts / ("provider-cancel-" + self.token)
        self.database_root.mkdir(parents=True, exist_ok=True)
        self.evidence_path = self.artifacts / "provider-cancel-evidence.json"
        self.process_state = {"agent": None, "receipt": None}
        self.observed = {"fixtureBefore": self._fixture_state(), "case": {"operations": [], "provider": {}, "cleanup": []}}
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
        self.observed["case"]["providerPort"] = self.provider.server_address[1]
        self._save()
        Agent = _load_agent()
        self.agent = Agent(self._argv(), self.artifacts, "provider-cancel-" + self.token)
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
            self.binary, "agent", "--db", str(self.database_root / "provider-cancel.db"), "--directory", str(self.root),
            "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1", "--model", "policy-model",
            "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--tool-policy", "none",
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
        if self.process_state["receipt"] is not None:
            return
        failures = []
        try:
            receipt = self.agent.close()
        except BaseException as error:
            receipt = {"closeError": type(error).__name__}
            failures.append(f"public Agent close raised {type(error).__name__}")
        self.process_state["receipt"] = receipt
        case = self.observed["case"]
        case["cleanup"].append({"agent": {"replyOk": bool(receipt.get("reply", {}).get("ok")), "exit": receipt.get("exit"), "fallback": receipt.get("fallback") is not None, "errorCount": len(receipt.get("errors", [])), "reaped": bool(receipt.get("reaped")), "readerStopped": bool(receipt.get("readerStopped")), "stdinClosed": bool(receipt.get("stdinClosed")), "stdoutClosed": bool(receipt.get("stdoutClosed"))}})
        failures.extend(self._agent_receipt_failures(receipt))
        try:
            self._save()
        except BaseException as error:
            failures.append(f"Agent cleanup evidence save failed: {type(error).__name__}")
        if failures:
            self.fail("; ".join(failures))

    def _cleanup_agent(self):
        self._close_agent()

    def _send(self, operation, fields=None, deadline=None):
        request_fields = fields or {}
        try:
            reply = self.agent.send(operation, _deadline=deadline, **request_fields)
        except BaseException as error:
            self.observed["case"]["operations"].append({"operation": operation, "fields": request_fields, "reply": {"transportError": type(error).__name__}})
            try:
                self._save()
            except BaseException as capture_error:
                self.observed["case"].setdefault("captureErrors", []).append(type(capture_error).__name__)
            raise
        self.observed["case"]["operations"].append({"operation": operation, "fields": request_fields, "reply": reply})
        self._save()
        return reply

    def _history(self, session):
        reply = self._send("session.history", {"sessionID": session})
        history = reply.get("result") if reply.get("ok") else None
        self.observed["case"].setdefault("historyReplies", []).append(reply)
        self.observed["case"]["history"] = history
        self._save()
        return reply, history

    def _provider_snapshot(self):
        with self.provider.lock:
            return {"accepts": self.provider.accepts, "requests": list(self.provider.requests), "activeHandlers": self.provider.active_handlers, "witness": self.provider.witness}

    def _shutdown_provider(self):
        if self.provider_state["started"]:
            self.provider.release_gate.set()
            self.observed["case"]["cleanup"].append({"providerGateReleased": True})
            try:
                self._save()
            except BaseException as error:
                self.observed["case"].setdefault("cleanupErrors", []).append(type(error).__name__)
            self.provider.shutdown()

    def _join_provider_thread(self):
        self.provider_thread.join(timeout=10)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            with self.provider.lock:
                if self.provider.active_handlers == 0:
                    break
            time.sleep(0.02)
        with self.provider.lock:
            outcome = {"threadStopped": not self.provider_thread.is_alive(), "activeHandlers": self.provider.active_handlers}
        self.observed["case"]["cleanup"].append({"providerThread": outcome})
        self._save()
        if not outcome["threadStopped"] or outcome["activeHandlers"] != 0:
            self.fail("provider listener or handler did not stop")

    def _close_provider_socket(self):
        self.provider.server_close()
        self.observed["case"]["cleanup"].append({"providerSocketClosed": True})
        self._save()

    def _wait_public_delta(self, text, session, item, start, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            match = next((entry["frame"] for entry in self.agent.frames[start:] if entry["frame"].get("event") == "text.delta" and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") == item and entry["frame"].get("content") == text), None)
            if match is not None:
                return match
            time.sleep(0.02)
        return next((entry["frame"] for entry in self.agent.frames[start:] if entry["frame"].get("event") == "text.delta" and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") == item and entry["frame"].get("content") == text), None)

    def _wait_public_event(self, event_name, session, item, start, timeout=2):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            match = next((entry["frame"] for entry in self.agent.frames[start:] if entry["frame"].get("event") == event_name and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") == item), None)
            if match is not None:
                return match
            time.sleep(0.02)
        return next((entry["frame"] for entry in self.agent.frames[start:] if entry["frame"].get("event") == event_name and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") == item), None)

    def _wait_history_text(self, session, text, timeout=15):
        deadline = time.monotonic() + timeout
        latest_reply = None
        latest = None
        while time.monotonic() < deadline:
            latest_reply, latest = self._history(session)
            if latest is not None and any(message.get("role") == "assistant" and message.get("content") == text for message in latest.get("messages", [])):
                break
            time.sleep(0.05)
        return latest_reply, latest

    def test_interrupt_closes_open_provider_stream_and_allows_next_item(self):
        self.agent.start()
        case = self.observed["case"]
        session = "provider-cancel-" + self.token
        first_item = "provider-cancel-first-" + self.token
        next_item = "provider-cancel-next-" + self.token
        created = self._send("session.create", {"sessionID": session})
        first_frame_start = len(self.agent.frames)
        prompted = self._send("session.prompt", {"sessionID": session, "itemID": first_item, "text": "FIRST", "resume": True})
        first_delta_flushed = self.provider.first_delta_flushed.wait(8)
        public_delta = self._wait_public_delta(FIRST_TEXT, session, first_item, first_frame_start, 8)
        first_socket_open = not self.provider.first_connection_closed.is_set()
        before_interrupt = self._provider_snapshot()
        case.update({"sessionID": session, "firstItemID": first_item, "nextItemID": next_item, "created": created, "prompted": prompted, "firstDeltaFlushed": first_delta_flushed, "publicDeltaObserved": public_delta, "firstSocketOpenBeforeInterrupt": first_socket_open, "providerBeforeInterrupt": before_interrupt})
        self._save()

        interrupt_started = time.monotonic()
        interrupted = self._send("session.interrupt", {"sessionID": session, "awaitSettlement": True}, interrupt_started + 8)
        interrupt_completed = time.monotonic()
        witness_ready = self.provider.first_connection_closed.wait(max(0, interrupt_started + 8 - time.monotonic()))
        with self.provider.lock:
            witness = self.provider.witness
            request_count_at_witness = witness.get("requestCount") if witness else len(self.provider.requests)
        interrupted_event = self._wait_public_event("execution.interrupted", session, first_item, first_frame_start)
        first_history_reply, first_history_after_interrupt = self._history(session)
        first_last_execution = first_history_after_interrupt.get("lastExecution") if first_history_after_interrupt else None
        case.update({"interruptStartedMonotonic": interrupt_started, "interruptCompletedMonotonic": interrupt_completed, "interruptReply": interrupted, "interruptEvent": interrupted_event, "firstHistoryAfterInterruptReply": first_history_reply, "firstHistoryAfterInterrupt": first_history_after_interrupt, "firstLastExecution": first_last_execution, "closeWitnessReady": witness_ready, "providerCloseWitness": witness, "requestCountAtWitness": request_count_at_witness, "providerAfterWitness": self._provider_snapshot()})
        self._save()

        interrupt_result = interrupted.get("result") or {}
        preflight = {
            "publicDeltaCorrelated": public_delta is not None,
            "oneOpenRequestBeforeInterrupt": first_socket_open and len(before_interrupt["requests"]) == 1,
            "interrupted": interrupted.get("ok") is True and interrupt_result.get("interrupted") is True,
            "witnessReady": witness_ready,
            "witnessKind": witness is not None and witness.get("kind") in ("eof", "reset"),
            "gateClosed": witness is not None and witness.get("gateOpen") is False and not self.provider.release_gate.is_set(),
            "oneRequestAtWitness": request_count_at_witness == 1 and len(case["providerAfterWitness"]["requests"]) == 1,
            "withinDeadline": witness is not None and interrupt_started <= witness["atMonotonic"] <= interrupt_started + 8,
            "userInterrupted": interrupted_event is not None and interrupted_event.get("reason") == "user" and first_last_execution is not None and first_last_execution.get("itemID") == first_item and first_last_execution.get("status") == "interrupted" and first_last_execution.get("reason") == "user",
        }
        case["preflight"] = preflight
        self._save()
        if not all(preflight.values()):
            self.fail("first provider stream did not pass the interrupt close-witness checks; NEXT was not issued")

        next_prompt = self._send("session.prompt", {"sessionID": session, "itemID": next_item, "text": "NEXT", "resume": True})
        next_history_reply, next_history = self._wait_history_text(session, NEXT_TEXT)
        next_completed_event = self._wait_public_event("execution.completed", session, next_item, first_frame_start)
        first_completed_events = [entry["frame"] for entry in self.agent.frames[first_frame_start:] if entry["frame"].get("event") == "execution.completed" and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") == first_item]
        retry_scheduled_frames = [entry["frame"] for entry in self.agent.frames[first_frame_start:] if entry["frame"].get("event") == "retry.scheduled" and entry["frame"].get("sessionID") == session and entry["frame"].get("itemID") in (first_item, next_item)]
        next_last_execution = next_history.get("lastExecution") if next_history else None
        provider_after_next = self._provider_snapshot()
        case.update({"nextPrompt": next_prompt, "nextHistoryReply": next_history_reply, "nextHistory": next_history, "nextCompletedEvent": next_completed_event, "firstCompletedEvents": first_completed_events, "retryScheduledFrames": retry_scheduled_frames, "nextLastExecution": next_last_execution, "providerAfterNext": provider_after_next})
        self._save()

        self._close_agent()
        provider_after_close = self._provider_snapshot()
        fixture_after = self._fixture_state()
        case["providerAfterClose"] = provider_after_close
        self.observed["fixtureAfter"] = fixture_after
        self._save()

        self.assertTrue(created.get("ok"))
        self.assertTrue(prompted.get("ok"))
        self.assertTrue(first_delta_flushed)
        self.assertIsNotNone(public_delta)
        self.assertEqual(public_delta.get("event"), "text.delta")
        self.assertEqual(public_delta.get("sessionID"), session)
        self.assertEqual(public_delta.get("itemID"), first_item)
        self.assertEqual(public_delta.get("content"), FIRST_TEXT)
        self.assertTrue(first_socket_open)
        self.assertTrue(interrupted.get("ok"))
        interrupt_result = interrupted.get("result") or {}
        self.assertTrue(interrupt_result.get("interrupted"))
        self.assertIsNotNone(interrupted_event)
        self.assertEqual(interrupted_event.get("reason"), "user")
        self.assertEqual(interrupted_event.get("itemID"), first_item)
        self.assertTrue(first_history_reply.get("ok"))
        self.assertEqual(first_last_execution.get("itemID"), first_item)
        self.assertEqual(first_last_execution.get("status"), "interrupted")
        self.assertEqual(first_last_execution.get("reason"), "user")
        self.assertTrue(witness_ready)
        self.assertIsNotNone(witness)
        self.assertIn(witness.get("kind"), ("eof", "reset"))
        self.assertFalse(witness.get("gateOpen"))
        self.assertEqual(request_count_at_witness, 1)
        self.assertGreaterEqual(witness["atMonotonic"], interrupt_started)
        self.assertLessEqual(witness["atMonotonic"] - interrupt_started, 8)
        self.assertEqual(len(before_interrupt["requests"]), 1)
        self.assertEqual(len(case["providerAfterWitness"]["requests"]), 1)
        self.assertTrue(next_prompt.get("ok"))
        self.assertTrue(next_history_reply.get("ok"))
        self.assertIsNotNone(next_completed_event)
        self.assertEqual(next_completed_event.get("sessionID"), session)
        self.assertEqual(next_completed_event.get("itemID"), next_item)
        self.assertEqual(first_completed_events, [])
        self.assertEqual(retry_scheduled_frames, [])
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == NEXT_TEXT for message in next_history.get("messages", [])))
        self.assertEqual(next_last_execution.get("itemID"), next_item)
        self.assertEqual(next_last_execution.get("status"), "completed")
        self.assertEqual(len(provider_after_next["requests"]), 2)
        self.assertEqual([request["path"] for request in provider_after_next["requests"]], ["/v1/chat/completions", "/v1/chat/completions"])
        self.assertTrue(any(message.get("role") == "user" and message.get("content") == "NEXT" for message in provider_after_next["requests"][1]["messages"]))
        users = [message for message in next_history.get("messages", []) if message.get("role") == "user"]
        self.assertIn("FIRST", [message.get("content") for message in users])
        self.assertIn("NEXT", [message.get("content") for message in users])
        self.assertEqual(fixture_after, self.observed["fixtureBefore"])
        self.assertFalse(self._agent_receipt_failures(self.process_state["receipt"]))

if __name__ == "__main__":
    unittest.main()
