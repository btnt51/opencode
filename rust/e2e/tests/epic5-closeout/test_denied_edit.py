"""E5-049 public denial and continuation observations."""

import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse

import test_coding_sequence
from test_coding_sequence import Agent, BINARY, BINARY_SHA256, managed, public_api

DENIED_EDIT = '{"error":{"type":"permission.rejected","message":"Permission denied: edit"},"content":[]}'


def tree(root):
    return {
        path.relative_to(root).as_posix(): (
            {"type": "symlink", "target": os.readlink(path)} if path.is_symlink()
            else {"type": "directory"} if path.is_dir()
            else {"type": "file", "hex": path.read_bytes().hex()}
        )
        for path in sorted(root.rglob("*"))
    }


class DenialHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with self.server.lock:
            index = len(self.server.requests)
            messages = [message for message in body.get("messages", [])
                        if message.get("role") in ("user", "assistant", "tool")]
            self.server.requests.append({"body": {"messages": messages}, "tree": tree(self.server.project)})
        if self.server.phase == "fresh":
            delta, finish = {"role": "assistant", "content": "DENIAL_FRESH_DONE"}, "stop"
        elif index < 2:
            name, arguments = [
                ("read", {"path": "value.txt"}),
                ("edit", {"path": "value.txt", "oldString": "old", "newString": "new"}),
            ][index]
            delta = {"role": "assistant", "tool_calls": [{
                "index": 0, "id": "denial-call-" + name, "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }]}
            finish = "tool_calls"
        else:
            delta, finish = {"role": "assistant", "content": "DENIAL_DONE"}, "stop"
        chunks = [
            {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
        ]
        data = (b"".join(b"data: " + json.dumps(chunk).encode() + b"\n\n" for chunk in chunks)
                + b"data: [DONE]\n\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class DenialProvider(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, project):
        super().__init__(("127.0.0.1", 0), DenialHandler)
        self.project = project
        self.requests = []
        self.lock = threading.Lock()
        self.phase = "sequence"


class DeniedEditTests(unittest.TestCase):
    rust_env = test_coding_sequence.CodingSequenceTests.rust_env
    rust_argv = test_coding_sequence.CodingSequenceTests.rust_argv

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="epic5-049-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project_temp = tempfile.TemporaryDirectory(
            prefix="epic5-049-", dir=os.environ["ROOT_SHELL_PROJECT_DIR"]
        )
        self.addCleanup(self.project_temp.cleanup)
        self.project = Path(self.project_temp.name).resolve()
        (self.project / "value.txt").write_bytes(b"old\n")
        self.initial = tree(self.project)
        self.server = DenialProvider(self.project)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_provider)
        self.report = {"initialTree": self.initial, "operations": []}
        self.artifacts = Path(os.environ["ROOT_SHELL_ARTIFACT_DIR"])
        self.artifacts.mkdir(parents=True, exist_ok=True)

    def stop_provider(self):
        if self.thread.is_alive():
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(5)

    def save(self, label):
        self.stop_provider()
        self.report.update({
            "requests": self.server.requests, "finalTree": tree(self.project),
            "providerClosed": not self.thread.is_alive() and self.server.fileno() == -1,
        })
        (self.artifacts / ("e5-049-" + label + ".json")).write_text(json.dumps(self.report, indent=2) + "\n")

    def rust_run(self):
        config = self.root / "permission.json"
        config.write_text(json.dumps({
            "projectID": "owned-fixture",
            "agentRules": [{"action": "read", "resource": "*", "effect": "allow"},
                           {"action": "edit", "resource": "value.txt", "effect": "deny"}],
        }))
        process = subprocess.Popen(
            [*self.rust_argv(), "--permission-config", str(config)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, bufsize=1, env=self.rust_env(),
        )
        agent = Agent(process)
        agent.stderr_thread = threading.Thread(
            target=lambda: [agent.stderr.append(line) for line in process.stderr], daemon=True
        )
        agent.stderr_thread.start()
        try:
            self.report["ready"] = agent.wait_ready()
            for op, fields in [
                ("session.create", {"sessionID": "denied-049"}),
                ("session.prompt", {"sessionID": "denied-049", "itemID": "denied-049-input",
                                    "text": "Read and edit value.txt.", "resume": False}),
                ("session.resume", {"sessionID": "denied-049"}),
                ("session.history", {"sessionID": "denied-049"}),
            ]:
                self.report["operations"].append({"op": op, "reply": agent.send(op, timeout=30, **fields)})
            self.report["firstTree"] = tree(self.project)
            self.server.phase = "fresh"
            for op, fields in [
                ("session.prompt", {"sessionID": "denied-049", "itemID": "denied-049-fresh",
                                    "text": "Continue without editing.", "resume": False}),
                ("session.resume", {"sessionID": "denied-049"}),
                ("session.history", {"sessionID": "denied-049"}),
            ]:
                self.report["operations"].append({"op": op, "reply": agent.send(op, timeout=30, **fields)})
            self.report["secondTree"] = tree(self.project)
            self.report["shellPidsBeforeClose"] = test_coding_sequence.observe_shell_pids(agent.events, "denied-049")
        finally:
            agent.close()
            self.report.update({"events": agent.events, "stderr": "".join(agent.stderr), "close": agent.close_outcome,
                                "cleanup": test_coding_sequence.observe_agent_cleanup(agent)})

    def test_rust(self):
        if "E5_049_RUST_OBSERVATION" in os.environ:
            self.report = json.loads(Path(os.environ["E5_049_RUST_OBSERVATION"]).read_text())
            self.check_rust()
            return
        try:
            self.rust_run()
        finally:
            self.save("rust")
        self.check_rust()

    def check_rust(self):
        self.assertTrue(all(op["reply"].get("ok") for op in self.report["operations"]))
        self.assertEqual(self.report["close"]["method"], "public-close")
        self.assertEqual(self.report["close"]["exit_code"], 0)
        self.assertTrue(self.report["close"]["reply"].get("ok"))
        test_coding_sequence.check_agent_cleanup(self, self.report["cleanup"])
        self.assertEqual(self.report["shellPidsBeforeClose"], [])
        first = self.report["operations"][3]["reply"]["result"]["messages"]
        final = self.report["operations"][-1]["reply"]["result"]["messages"]
        self.assertIn("PERMISSION_DENIED", json.dumps(first))
        self.assertIn("DENIAL_DONE", json.dumps(first))
        self.assertNotIn("DENIAL_FRESH_DONE", json.dumps(first))
        self.assertIn("DENIAL_FRESH_DONE", json.dumps(final))
        self.assertTrue(any(message.get("role") == "user" and message.get("itemID") == "denied-049-fresh"
                            for message in final))
        for name in ("read", "edit"):
            call_id = "denial-call-" + name
            messages = [message for message in first if message.get("role") == "tool"
                        and message.get("tool_call_id") == call_id]
            self.assertEqual(len(messages), 1)
            content = messages[0]["content"]
            if name == "read":
                self.assertEqual(content, "Read file value.txt, lines 1-1\n1: old")
            else:
                self.assertEqual(content, DENIED_EDIT)
            model = self.model_results(call_id)
            self.assertTrue(model)
            self.assertTrue(all(message["content"] == content for message in model))
        completed = [event for event in self.report["events"] if event.get("event") == "tool.completed"
                     and event.get("sessionID") == "denied-049" and event.get("callID") == "denial-call-edit"]
        self.assertEqual(len(completed), 1)
        self.assertTrue(completed[0]["isError"])
        self.assertEqual(completed[0]["output"]["code"], "PERMISSION_DENIED")
        self.check_trees()

    def model_results(self, call_id):
        return [message for request in self.report["requests"] for message in request["body"].get("messages", [])
                if message.get("role") == "tool" and message.get("tool_call_id") == call_id]

    def check_trees(self):
        initial = self.report["initialTree"]
        self.assertEqual(initial, {"value.txt": {"type": "file", "hex": bytes.fromhex("6f6c640a").hex()}})
        self.assertEqual(self.report["firstTree"], initial)
        self.assertEqual(self.report["secondTree"], initial)
        self.assertEqual(self.report["finalTree"], initial)
        self.assertTrue(self.report["providerClosed"])
        self.assertGreaterEqual(len(self.report["requests"]), 4)
        self.assertTrue(all(request["tree"] == initial for request in self.report["requests"]))

    def original_run(self):
        self.assertEqual(hashlib.sha256(BINARY.read_bytes()).hexdigest(), BINARY_SHA256)
        home = self.root / "home"
        home.mkdir()
        env = {
            "HOME": str(home), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
            "TMPDIR": str(self.root), "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
        }
        for key in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
            env[key] = str(home / key)
            Path(env[key]).mkdir()
        env["OPENCODE_CONFIG_DIR"] = env["XDG_CONFIG_HOME"]
        profile = {
            "model": "rooth/local", "default_agent": "rooth", "compaction": {"auto": False},
            "agents": {"rooth": {"mode": "primary", "model": "rooth/local", "steps": 4,
                                 "permissions": [
                                     {"action": "read", "resource": "*", "effect": "allow"},
                                     {"action": "edit", "resource": "value.txt", "effect": "deny"},
                                 ]},
                       "title": {"disabled": True}},
            "providers": {"rooth": {
                "package": "@opencode/ai/providers/openai-compatible",
                "settings": {"apiKey": "synthetic-rooth-key",
                             "baseURL": f"http://127.0.0.1:{self.server.server_port}/v1", "transport": "http"},
                "models": {"local": {"capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
                                     "limit": {"context": 65536, "output": 256}}},
            }},
        }
        (Path(env["XDG_CONFIG_HOME"]) / "opencode.json").write_text(json.dumps(profile))
        with managed(BINARY, self.project, env, self.root / "original.log") as (process, base):
            deadline = time.monotonic() + 38
            while True:
                try:
                    public_api(base, env, "/api/info")
                    break
                except urllib.error.HTTPError as error:
                    if error.code != 503 or time.monotonic() >= deadline:
                        raise
                    time.sleep(0.1)
            location = urllib.parse.urlencode({"location[directory]": str(self.project)})
            public_api(base, env, "/api/plugin?" + location)
            public_api(base, env, "/api/model?" + location)
            created = public_api(base, env, "/api/session", {
                "agent": "rooth", "model": {"providerID": "rooth", "id": "local"},
                "location": {"directory": str(self.project)},
            })
            self.report["operations"].append({"op": "create", "reply": created})
            prefix = "/api/session/" + created["data"]["id"]
            for text, marker, tree_key in [
                ("Read and edit value.txt.", "DENIAL_DONE", "firstTree"),
                ("Continue without editing.", "DENIAL_FRESH_DONE", "secondTree"),
            ]:
                if tree_key == "secondTree":
                    self.server.phase = "fresh"
                reply = public_api(base, env, prefix + "/prompt", {"text": text, "resume": True})
                self.report["operations"].append({"op": "prompt", "reply": reply})
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    history = public_api(base, env, prefix + "/message?order=asc&limit=100")
                    self.report["history"] = history
                    if marker in json.dumps(history) and any(
                        item.get("type") == "assistant" and item.get("finish") == "stop"
                        and marker in json.dumps(item) for item in history["data"]
                    ):
                        break
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Original did not complete " + tree_key)
                self.report[tree_key] = tree(self.project)
        self.report["serviceExit"] = process.poll()

    def test_original(self):
        archive = os.environ.get("E5_049_ORIGINAL_OBSERVATION")
        if "E5_049_ORIGINAL_OBSERVATION" in os.environ:
            self.report = json.loads(Path(archive).read_text())
            self.check_original()
            return
        try:
            self.original_run()
        finally:
            self.save("original")
        self.check_original()

    def check_original(self):
        self.assertTrue(self.report["providerClosed"])
        self.assertIsNotNone(self.report["serviceExit"])
        self.assertGreaterEqual(len(self.report["requests"]), 4)
        for key in ("firstTree", "secondTree", "finalTree"):
            self.assertEqual(self.report[key], self.report["initialTree"])
        self.assertEqual(self.report["initialTree"], {"value.txt": {"type": "file", "hex": b"old\n".hex()}})
        self.assertTrue(all(request["tree"] == self.report["initialTree"] for request in self.report["requests"]))
        history = self.report["history"]["data"]
        self.assertTrue(any(item.get("type") == "assistant" and item.get("finish") == "stop"
                            and "DENIAL_DONE" in json.dumps(item) for item in history))
        done = next(index for index, item in enumerate(history)
                    if item.get("type") == "assistant" and item.get("finish") == "stop"
                    and "DENIAL_DONE" in json.dumps(item))
        fresh = next(index for index, item in enumerate(history)
                     if item.get("type") == "user" and "Continue without editing." in json.dumps(item))
        self.assertLess(done, fresh)
        self.assertTrue(any(item.get("type") == "assistant" and item.get("finish") == "stop"
                            and "DENIAL_FRESH_DONE" in json.dumps(item) for item in history))
        parts = [part for item in history for part in item.get("content", []) if part.get("type") == "tool"]
        for name in ("read", "edit"):
            matches = [part for part in parts if part.get("id") == "denial-call-" + name]
            self.assertEqual(len(matches), 1)
            self.assertEqual(matches[0]["name"], name)
            state = matches[0]["state"]
            if name == "read":
                self.assertEqual(state["status"], "completed")
                expected = "Read file value.txt, lines 1-1\n1: old"
                self.assertEqual("\n".join(part["text"] for part in state["content"] if part.get("type") == "text"), expected)
            else:
                self.assertEqual(state["status"], "error")
            results = [message for request in self.report["requests"]
                       for message in request["body"].get("messages", [])
                       if message.get("role") == "tool" and message.get("tool_call_id") == "denial-call-" + name]
            self.assertTrue(results)
            if name == "read":
                self.assertTrue(all(message["content"] == expected for message in results))
            else:
                self.assertTrue(all(message["content"] == DENIED_EDIT for message in results))


if __name__ == "__main__":
    unittest.main()
