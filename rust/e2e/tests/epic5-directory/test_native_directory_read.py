"""Black-box native JSONL checks for the public directory-read contract."""

import json
import os
import pathlib
import queue
import subprocess
import threading
import time
import unittest
import uuid

import original_directory_observer as fixture


CASES = {
    "DIR01A": {
        "arguments": {"path": "cases/dir", "offset": 2, "limit": 2},
        "content": "Read directory cases/dir, entries 2-3\na.txt\nb.txt\n[Output truncated. Continue reading with offset: 4]",
        "page": {"entries": [{"path": "a.txt", "type": "file"}, {"path": "b.txt", "type": "file"}], "truncated": True, "next": 4},
    },
    "DIR01B": {
        "arguments": {"path": "cases/dir", "offset": 4, "limit": 2},
        "content": "Read directory cases/dir, entries 4-4\nlink",
        "page": {"entries": [{"path": "link", "type": "symlink"}], "truncated": False},
    },
    "DIR04": {
        "arguments": {"path": "cases/mixed"},
        "content": "Read directory cases/mixed, entries 1-6\nd/\n.hidden\na.txt\nA.txt\nä.txt\nz.txt",
        "page": {"entries": [{"path": "d/", "type": "directory"}, {"path": ".hidden", "type": "file"}, {"path": "a.txt", "type": "file"}, {"path": "A.txt", "type": "file"}, {"path": "ä.txt", "type": "file"}, {"path": "z.txt", "type": "file"}], "truncated": False},
    },
}


class JsonlAgent:
    def __init__(self, binary, db, project, base_url, bun, host, permission_config=None):
        command = [binary, "agent", "--db", str(db), "--directory", str(project), "--base-url", base_url,
                   "--model", "fixture", "--bun", bun, "--host", host, "--step-accounting", "logical",
                   "--restart-recovery", "managed", "--tool-policy", "read", "--max-steps", "4", "--timeout-ms", "5000"]
        if permission_config is not None:
            command.extend(["--permission-config", str(permission_config)])
        self.process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1,
        )
        self.frames = queue.Queue()
        self.replies = {}
        self.events = []
        self.lock = threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        self.stderr_reader = threading.Thread(target=self._discard_stderr, daemon=True)
        self.stderr_reader.start()
        self.counter = 0

    def wait_ready(self):
        ready = self._next_frame(70)
        if ready != {"event": "ready", "protocol": "m2a/2"}:
            raise RuntimeError("native agent did not announce public m2a/2 readiness")

    def _discard_stderr(self):
        for _line in self.process.stderr:
            pass

    def _read(self):
        for line in self.process.stdout:
            try:
                self.frames.put(json.loads(line))
            except json.JSONDecodeError:
                self.frames.put({"_invalid_jsonl": True})
        self.frames.put(None)

    def _next_frame(self, timeout):
        frame = self.frames.get(timeout=timeout)
        if frame is None:
            raise RuntimeError("native agent stdout closed before the expected public frame")
        return frame

    def request(self, operation, timeout=10, **fields):
        self.counter += 1
        request_id = "req-" + str(self.counter)
        self.process.stdin.write(json.dumps({"id": request_id, "op": operation, **fields}) + "\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = self._next_frame(max(0.01, deadline - time.monotonic()))
            if frame.get("id") == request_id:
                return frame
            if "event" in frame:
                self.events.append(frame)
        raise TimeoutError("public JSONL request did not receive a correlated reply")

    def wait_terminal(self, session_id, item_id):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            frame = self._next_frame(max(0.01, deadline - time.monotonic()))
            if "event" in frame:
                self.events.append(frame)
                if frame.get("event") in ("execution.completed", "execution.failed", "execution.interrupted") and frame.get("sessionID") == session_id and frame.get("itemID") == item_id:
                    return frame
        raise TimeoutError("public execution did not reach a root terminal event")

    def close(self):
        observed = {"close_reply": None, "exit_code": None, "reaped": False, "elapsed_ms": None, "forced": False}
        started = time.monotonic()
        deadline = started + 10
        if self.process.poll() is None:
            try:
                observed["close_reply"] = self.request("close", timeout=max(0.01, deadline - time.monotonic()))
            except Exception:
                observed["close_reply"] = None
            try:
                observed["exit_code"] = self.process.wait(timeout=max(0.01, deadline - time.monotonic()))
                observed["reaped"] = True
            except subprocess.TimeoutExpired:
                observed["forced"] = True
                self.process.kill()
                try:
                    observed["exit_code"] = self.process.wait(timeout=1)
                    observed["reaped"] = True
                except subprocess.TimeoutExpired:
                    pass
        else:
            observed["exit_code"] = self.process.returncode
            observed["reaped"] = True
        observed["elapsed_ms"] = round((time.monotonic() - started) * 1000)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream:
                stream.close()
        self.reader.join(timeout=1)
        self.stderr_reader.join(timeout=1)
        observed["reader_stopped"] = not self.reader.is_alive() and not self.stderr_reader.is_alive()
        return observed


class NativeDirectoryRead(unittest.TestCase):
    def test_public_directory_reads(self):
        binary = os.environ["OPENCODE_RUST_BIN"]
        bun = os.environ["OPENCODE_BUN"]
        host = os.environ["OPENCODE_BRIDGE_HOST"]
        project = pathlib.Path(os.environ["OPENCODE_EPIC5_PROJECT"]).resolve()
        artifacts = pathlib.Path(os.environ["OPENCODE_EPIC5_ARTIFACTS"]).resolve()
        project.mkdir(parents=True, exist_ok=True)
        artifacts.mkdir(parents=True, exist_ok=True)
        fixture.make_fixtures(project)
        before = fixture.snapshot(project)
        provider = fixture.ProviderState()
        import http.server
        import socket

        provider_socket = socket.socket()
        provider_socket.bind(("127.0.0.1", 0))
        port = provider_socket.getsockname()[1]
        provider_socket.close()
        provider_server = http.server.ThreadingHTTPServer(("127.0.0.1", port), fixture.provider_handler(provider))
        provider_thread = threading.Thread(target=provider_server.serve_forever, daemon=True)
        provider_thread.start()
        observations = {"fixture_before": before, "cases": {}, "cleanup": {}, "provider_errors": []}
        expected = {}
        try:
            for case_id, contract in CASES.items():
                provider.active_case = case_id
                provider.calls[case_id] = contract["arguments"]
                observations["cases"][case_id] = {"arguments": contract["arguments"], "call_id": "read-call-" + case_id}
                (artifacts / "native-directory-observations.json").write_text(json.dumps(observations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                db = artifacts / (case_id.lower() + "-" + uuid.uuid4().hex + ".sqlite")
                agent = JsonlAgent(binary, db, project, "http://127.0.0.1:" + str(port) + "/v1", bun, host)
                try:
                    agent.wait_ready()
                    session_id = "read-" + case_id.lower()
                    create = agent.request("session.create", sessionID=session_id)
                    item_id = "item-" + case_id.lower()
                    prompt = agent.request("session.prompt", sessionID=session_id, itemID=item_id, text="Inspect the requested directory.")
                    terminal = agent.wait_terminal(session_id, item_id)
                    history = agent.request("session.history", sessionID=session_id)
                    observations["cases"][case_id].update({
                        "create": create, "prompt": prompt, "terminal": terminal, "history": history,
                        "events": list(agent.events), "provider_requests": [item for item in provider.requests if item["case_id"] == case_id],
                        "provider_continuation_content": provider.calls.get(case_id + "_content"),
                    })
                    expected[case_id] = contract
                finally:
                    cleanup = agent.close()
                    observations["cleanup"][case_id] = cleanup
                    (artifacts / "native-directory-observations.json").write_text(json.dumps(observations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            observations["provider_errors"] = list(provider.errors)
            observations["fixture_after"] = fixture.snapshot(project)
            (artifacts / "native-directory-observations.json").write_text(json.dumps(observations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        finally:
            provider_server.shutdown()
            provider_server.server_close()
            provider_thread.join(timeout=1)
            observations["provider_closed"] = not provider_thread.is_alive()
            observations["fixture_after"] = fixture.snapshot(project)
            (artifacts / "native-directory-observations.json").write_text(json.dumps(observations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        for case_id, contract in expected.items():
            observation = observations["cases"][case_id]
            self.assertTrue(observation["create"].get("ok"), case_id + " session.create failed")
            self.assertTrue(observation["prompt"].get("ok"), case_id + " session.prompt failed")
            self.assertEqual(observation["terminal"].get("event"), "execution.completed", case_id)
            self.assertEqual(observation["terminal"].get("steps"), 2, case_id)
            tool_events = [event for event in observation["events"] if event.get("event") == "tool.completed" and event.get("sessionID") == observation["create"].get("result", {}).get("sessionID")]
            self.assertEqual(len(tool_events), 1, case_id)
            self.assertEqual(tool_events[0].get("callID"), "read-call-" + case_id)
            self.assertEqual(tool_events[0].get("name"), "read")
            self.assertEqual(tool_events[0].get("content"), contract["content"])
            self.assertIn("isError", tool_events[0])
            self.assertIs(tool_events[0]["isError"], False)
            self.assertEqual(tool_events[0].get("itemID"), "item-" + case_id.lower())
            self.assertEqual(tool_events[0].get("output"), {"type": "list-page", **contract["page"]})
            history = observation["history"].get("result", {})
            self.assertTrue(observation["history"].get("ok"), case_id + " history failed")
            messages = history.get("messages", [])
            tool_messages = [message for message in messages if message.get("role") == "tool" and message.get("tool_call_id") == "read-call-" + case_id]
            self.assertEqual(len(tool_messages), 1, case_id)
            self.assertEqual(tool_messages[0].get("content"), contract["content"])
            self.assertEqual(observation["provider_continuation_content"], contract["content"])
            requests = observation["provider_requests"]
            self.assertEqual(len(requests), 2, case_id)
            self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == "read-call-" + case_id and message.get("content") == contract["content"] for message in requests[1].get("messages", [])), case_id + " second provider request lacked matching tool result")
            assistant = [message for message in messages if message.get("role") == "assistant"]
            self.assertTrue(any(message.get("content") == "FILE_DONE" for message in assistant), case_id + " missing final model response")
        for case_id, cleanup in observations["cleanup"].items():
            self.assertTrue(cleanup["reaped"], case_id + " native process was not reaped")
            self.assertLessEqual(cleanup["elapsed_ms"], 10000, case_id + " close exceeded ten seconds")
            self.assertFalse(cleanup["forced"], case_id + " required forced termination")
            self.assertTrue(cleanup["reader_stopped"], case_id + " stdout reader did not stop")
            self.assertIsInstance(cleanup["close_reply"], dict, case_id + " public close reply was not observed")
            self.assertIs(cleanup["close_reply"].get("ok"), True, case_id + " public close did not succeed")
            self.assertIn("result", cleanup["close_reply"], case_id + " public close reply omitted result")
            self.assertIsNone(cleanup["close_reply"]["result"], case_id + " public close result was not null")
            self.assertEqual(cleanup["exit_code"], 0, case_id + " native agent did not exit normally")
        self.assertEqual(observations["provider_errors"], [])
        self.assertTrue(observations["provider_closed"])
        self.assertEqual(observations["fixture_before"], observations["fixture_after"])
