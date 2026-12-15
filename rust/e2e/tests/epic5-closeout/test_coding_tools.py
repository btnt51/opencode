"""E5-052 coding profile, write rules, and unavailable tool observations."""

import http.server
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import threading
import unittest

import test_coding_sequence as sequence
import test_denied_edit as denial

UNAVAILABLE = 'No tool named "shell" is currently available. Please use a tool from the available tool list.'


class CodingHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages = [message for message in body.get("messages", [])
                    if message.get("role") in ("user", "assistant", "tool")]
        tools = [tool.get("name") or tool.get("function", {}).get("name") for tool in body.get("tools", [])]
        with self.server.lock:
            index = len(self.server.requests)
            self.server.requests.append({"messages": messages, "tools": tools, "tree": denial.tree(self.server.project)})
        if self.server.fresh:
            delta, finish = {"role": "assistant", "content": "CODING_NEXT_DONE"}, "stop"
        elif index < len(self.server.calls):
            name, arguments = self.server.calls[index]
            delta = {"role": "assistant", "tool_calls": [{
                "index": 0, "id": "extended-call-" + name, "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }]}
            finish = "tool_calls"
        else:
            delta, finish = {"role": "assistant", "content": "CODING_SEQUENCE_DONE"}, "stop"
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


class CodingProvider(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, project):
        super().__init__(("127.0.0.1", 0), CodingHandler)
        self.project = project
        self.lock = threading.Lock()
        self.requests = []
        self.calls = []
        self.fresh = False


class CodingToolsTests(unittest.TestCase):
    rust_env = sequence.CodingSequenceTests.rust_env
    rust_argv = sequence.CodingSequenceTests.rust_argv

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="epic5-coding-tools-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project_temp = tempfile.TemporaryDirectory(
            prefix="epic5-coding-tools-", dir=os.environ["ROOT_SHELL_PROJECT_DIR"]
        )
        self.addCleanup(self.project_temp.cleanup)
        self.project = Path(self.project_temp.name).resolve()
        (self.project / "value.txt").write_bytes(b"old\n")
        self.server = CodingProvider(self.project)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_provider)
        self.report = {"initialTree": denial.tree(self.project), "operations": []}
        self.artifacts = Path(os.environ["ROOT_SHELL_ARTIFACT_DIR"])
        self.artifacts.mkdir(parents=True, exist_ok=True)

    def stop_provider(self):
        if self.thread.is_alive():
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(5)

    def run_case(self, label, calls, rules=None, created=None):
        self.server.calls = calls
        if created is not None:
            (self.project / "created.txt").write_bytes(created)
            self.report["initialTree"] = denial.tree(self.project)
        argv = self.rust_argv()
        self.assertEqual(argv[argv.index("--max-steps") + 1], "4")
        if rules:
            config = self.root / "permission.json"
            config.write_text(json.dumps({"projectID": "owned-fixture", "agentRules": rules}))
            argv.extend(["--permission-config", str(config)])
        process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, bufsize=1, env=self.rust_env())
        agent = sequence.Agent(process)
        agent.stderr_thread = threading.Thread(
            target=lambda: [agent.stderr.append(line) for line in process.stderr], daemon=True
        )
        agent.stderr_thread.start()
        try:
            self.report["ready"] = agent.wait_ready()
            for op, fields in [
                ("session.create", {"sessionID": "coding-tools"}),
                ("session.prompt", {"sessionID": "coding-tools", "itemID": "coding-tools-first",
                                    "text": "Run the requested tools.", "resume": False}),
                ("session.resume", {"sessionID": "coding-tools"}),
                ("session.history", {"sessionID": "coding-tools"}),
            ]:
                self.report["operations"].append({"op": op, "reply": agent.send(op, timeout=30, **fields)})
            self.report["firstTree"] = denial.tree(self.project)
            if rules:
                self.server.fresh = True
                for op, fields in [
                    ("session.prompt", {"sessionID": "coding-tools", "itemID": "coding-tools-next",
                                        "text": "Continue without tools.", "resume": False}),
                    ("session.resume", {"sessionID": "coding-tools"}),
                    ("session.history", {"sessionID": "coding-tools"}),
                ]:
                    self.report["operations"].append({"op": op, "reply": agent.send(op, timeout=30, **fields)})
        finally:
            agent.close()
            self.stop_provider()
            self.report.update({
                "events": agent.events, "cleanup": sequence.observe_agent_cleanup(agent),
                "close": agent.close_outcome, "requests": self.server.requests,
                "finalTree": denial.tree(self.project),
                "providerClosed": not self.thread.is_alive() and self.server.fileno() == -1,
            })
            (self.artifacts / ("e5-052-" + label + ".json")).write_text(json.dumps(self.report, indent=2) + "\n")

        self.assertTrue(all(op["reply"].get("ok") for op in self.report["operations"]))
        self.assertEqual(self.report["close"]["method"], "public-close")
        self.assertTrue(self.report["close"]["reply"]["ok"])
        sequence.check_agent_cleanup(self, self.report["cleanup"])
        self.assertTrue(self.report["providerClosed"])
        self.assertEqual(self.report["firstTree"], self.report["finalTree"])
        expected_tools = ["read", "write", "edit"]
        if not rules or not any(rule["action"] == "shell" for rule in rules):
            expected_tools.append("shell")
        for request in self.server.requests:
            self.assertEqual(request["tools"], expected_tools)
        history = self.report["operations"][3]["reply"]["result"]["messages"]
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "CODING_SEQUENCE_DONE"
                            for message in history))
        if rules:
            final = self.report["operations"][-1]["reply"]["result"]["messages"]
            self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "CODING_NEXT_DONE"
                                for message in final))
        for name, _arguments in calls:
            call_id = "extended-call-" + name
            messages = [message for message in history if message.get("role") == "tool"
                        and message.get("tool_call_id") == call_id]
            self.assertEqual(len(messages), 1, name)
            model = [message for request in self.server.requests for message in request["messages"]
                     if message.get("role") == "tool" and message.get("tool_call_id") == call_id]
            self.assertTrue(model, name)
            self.assertTrue(all(message["content"] == messages[0]["content"] for message in model), name)
        return history

    def test_coding_write_creates_file(self):
        calls = [("write", {"path": "created.txt", "content": "created\n"})]
        history = self.run_case("coding-write", calls)
        self.assertEqual([tool["function"]["name"] for message in self.server.requests[-1]["messages"]
                          if message.get("role") == "assistant" for tool in message.get("tool_calls", [])],
                         ["write"])
        self.assertTrue(all(request["tools"] == ["read", "write", "edit", "shell"]
                            for request in self.server.requests))
        results = {message["tool_call_id"]: message["content"] for message in history if message.get("role") == "tool"}
        self.assertEqual(results["extended-call-write"], "Created file successfully: created.txt")
        self.assertEqual((self.project / "created.txt").read_bytes(), b"created\n")
        self.assertEqual((self.project / "value.txt").read_bytes(), b"old\n")

    def test_coding_global_shell_deny(self):
        marker = self.project / "unexpected-shell.txt"
        calls = [("shell", {"command": "printf 'UNEXPECTED\\n' > " + shlex.quote(str(marker)), "timeout": 5000})]
        history = self.run_case("shell-denied", calls, [{"action": "shell", "resource": "*", "effect": "deny"}])
        self.assertTrue(all(request["tools"] == ["read", "write", "edit"] for request in self.server.requests))
        self.assertIn("TOOL_UNAVAILABLE", json.dumps(history))
        messages = [message for message in history if message.get("role") == "tool"
                    and message.get("tool_call_id") == "extended-call-shell"]
        self.assertEqual(len(messages), 1)
        error = json.loads(messages[0]["content"])["error"]
        self.assertEqual(error["type"], "tool.execution")
        self.assertEqual(error["message"], UNAVAILABLE)
        completed = [event for event in self.report["events"] if event.get("event") == "tool.completed"
                     and event.get("sessionID") == "coding-tools" and event.get("callID") == "extended-call-shell"]
        self.assertEqual(len(completed), 1)
        self.assertTrue(completed[0]["isError"])
        self.assertEqual(completed[0]["output"]["code"], "TOOL_UNAVAILABLE")
        self.assertEqual(completed[0]["output"]["message"], UNAVAILABLE)
        self.assertEqual(completed[0]["content"], messages[0]["content"])
        model_results = [message for request in self.server.requests for message in request["messages"]
                         if message.get("role") == "tool" and message.get("tool_call_id") == "extended-call-shell"]
        self.assertTrue(model_results)
        self.assertTrue(all(json.loads(message["content"])["error"] == error for message in model_results))
        self.assertFalse(any(event.get("event") == "tool.started" and event.get("name") == "shell"
                             for event in self.report["events"]))
        self.assertFalse(marker.exists())
        self.assertEqual(self.report["finalTree"], self.report["initialTree"])

    def check_write_denied(self, label, existing):
        history = self.run_case(label, [("write", {"path": "created.txt", "content": "created\n"})],
                                [{"action": "edit", "resource": "created.txt", "effect": "deny"}],
                                created=existing)
        messages = [message for message in history if message.get("role") == "tool"
                    and message.get("tool_call_id") == "extended-call-write"]
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["content"], denial.DENIED_EDIT)
        self.assertEqual(self.report["finalTree"], self.report["initialTree"])
        if existing is None:
            self.assertFalse((self.project / "created.txt").exists())
        else:
            self.assertEqual((self.project / "created.txt").read_bytes(), existing)

    def test_write_denied_creation(self):
        self.check_write_denied("write-denied-create", None)

    def test_write_denied_overwrite(self):
        self.check_write_denied("write-denied-overwrite", b"prior\n")


if __name__ == "__main__":
    unittest.main()
