"""E5-047 paired public CLI/HTTP observations of one coding session."""

import hashlib
import http.server
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid

TESTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS / "native-shell"))
sys.path.insert(0, str(TESTS / "m3-crash-continuation"))
from test_shell import Agent
from observe_original import BINARY, BINARY_SHA256, managed, public_api


def observe_shell_pids(events, session):
    observations = []
    for event in events:
        if event.get("event") != "tool.started" or event.get("sessionID") != session or event.get("name") != "shell":
            continue
        pid = event.get("pid")
        if not isinstance(pid, int) or pid <= 0:
            raise AssertionError("shell start did not publish a valid PID")
        try:
            os.kill(pid, 0)
            exists = True
        except ProcessLookupError:
            exists = False
        except PermissionError:
            exists = True
        observations.append({"pid": pid, "exists": exists})
    return observations


def observe_agent_cleanup(agent):
    return {
        "exit": agent.process.poll(),
        "stdoutReaderStopped": not agent.reader_thread.is_alive(),
        "stderrReaderStopped": not agent.stderr_thread.is_alive(),
        "handlesClosed": {name: getattr(agent.process, name).closed for name in ("stdin", "stdout", "stderr")},
    }


def check_agent_cleanup(test, observation):
    test.assertEqual(observation["exit"], 0)
    test.assertTrue(observation["stdoutReaderStopped"])
    test.assertTrue(observation["stderrReaderStopped"])
    test.assertEqual(observation["handlesClosed"], {"stdin": True, "stdout": True, "stderr": True})


class SequenceHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with self.server.lock:
            index = len(self.server.requests)
            self.server.requests.append({
                "body": body, "fileHex": self.server.fixture.read_bytes().hex(),
                "path": self.path,
            })
        if self.path.endswith("/responses/compact"):
            encoded = json.dumps({
                "object": "response.compaction",
                "output": [{"type": "compaction", "id": "cmp2", "encrypted_content": "opaque2"}],
            }).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)
            return
        if self.path.endswith("/responses"):
            is_trigger = any(isinstance(item, dict) and item.get("type") == "compaction_trigger"
                             for item in body.get("input", []))
            if is_trigger:
                response = {
                    "id": "resp_comp", "status": "completed",
                    "output": [{"type": "compaction", "id": "cmp1", "encrypted_content": "opaque"}],
                }
                frames = [{"type": "response.completed", "response": response}]
            else:
                content = "CODING_" + self.server.phase.upper()
                item = {"id": "msg_prompt", "type": "message", "role": "assistant", "status": "completed",
                        "content": [{"type": "output_text", "text": content, "annotations": []}]}
                response = {"id": "resp_prompt", "status": "completed", "output": [item]}
                frames = [
                    {"type": "response.created", "response": {"id": "resp_prompt", "status": "in_progress"}},
                    {"type": "response.output_item.added", "output_index": 0,
                     "item": {**item, "status": "in_progress", "content": []}},
                    {"type": "response.content_part.added", "output_index": 0, "content_index": 0,
                     "item_id": item["id"], "part": {"type": "output_text", "text": ""}},
                    {"type": "response.output_text.delta", "output_index": 0, "content_index": 0,
                     "item_id": item["id"], "delta": content},
                    {"type": "response.output_text.done", "output_index": 0, "content_index": 0,
                     "item_id": item["id"], "text": content},
                    {"type": "response.content_part.done", "output_index": 0, "content_index": 0,
                     "item_id": item["id"], "part": {"type": "output_text", "text": content}},
                    {"type": "response.output_item.done", "output_index": 0, "item": item},
                    {"type": "response.completed", "response": response},
                ]
            encoded = b"".join(b"data: " + json.dumps(frame).encode() + b"\n\n" for frame in frames)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)
            return
        calls = [
            ("read", {"path": "value.txt"}),
            ("edit", {"path": "value.txt", "oldString": "old", "newString": "new"}),
            ("shell", {
                "command": """test "$(cat value.txt)" = new && printf 'CHECK_OK\\n'""",
                "workdir": str(self.server.fixture.parent), "timeout": 5000,
            }),
        ]
        if self.server.original:
            calls[2][1]["description"] = "Check the edited value"
        if self.server.phase != "sequence":
            delta = {"role": "assistant", "content": "CODING_" + self.server.phase.upper()}
            finish = "stop"
        elif index < len(calls):
            name, arguments = calls[index]
            delta = {"role": "assistant", "tool_calls": [{
                "index": 0, "id": "coding-call-" + name, "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }]}
            finish = "tool_calls"
        else:
            delta = {"role": "assistant", "content": "CODING_DONE"}
            finish = "stop"
        chunks = [
            {"id": "coding-fixture", "object": "chat.completion.chunk",
             "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            {"id": "coding-fixture", "object": "chat.completion.chunk",
             "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
        ]
        data = ("".join("data: " + json.dumps(chunk) + "\n\n" for chunk in chunks)
                + "data: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class SequenceProvider(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, fixture):
        super().__init__(("127.0.0.1", 0), SequenceHandler)
        self.fixture = fixture
        self.requests = []
        self.lock = threading.Lock()
        self.original = False
        self.phase = "sequence"


class CodingSequenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.serve_token = uuid.uuid4().hex

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="epic5-047-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project_temp = tempfile.TemporaryDirectory(
            prefix="epic5-047-", dir=os.environ["ROOT_SHELL_PROJECT_DIR"]
        )
        self.addCleanup(self.project_temp.cleanup)
        self.project = Path(self.project_temp.name).resolve()
        self.fixture = self.project / "value.txt"
        self.fixture.write_bytes(b"old\n")
        self.server = SequenceProvider(self.fixture)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_provider)
        self.report = {"initialHex": self.fixture.read_bytes().hex(), "operations": []}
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
            "requests": self.server.requests,
            "finalHex": self.fixture.read_bytes().hex(),
            "providerClosed": not self.thread.is_alive() and self.server.fileno() == -1,
        })
        (self.artifacts / ("e5-047-" + label + ".json")).write_text(
            json.dumps(self.report, indent=2) + "\n"
        )

    def rust_env(self):
        return {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.root), "TMPDIR": str(self.root), "LANG": "C.UTF-8",
        }

    def rust_argv(self):
        return [
            os.environ["ROOT_SHELL_RUST_BIN"], "agent",
            "--db", str(self.root / "owned.sqlite"), "--directory", str(self.project),
            "--base-url", f"http://127.0.0.1:{self.server.server_port}/v1",
            "--model", "fixture", "--bun", os.environ["ROOT_SHELL_BUN"],
            "--host", os.environ["ROOT_SHELL_HOST"], "--step-accounting", "logical",
            "--restart-recovery", "managed", "--tool-policy", "coding",
            "--max-steps", "4", "--timeout-ms", "5000",
        ]

    def rust_run(self):
        argv = self.rust_argv()
        process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, bufsize=1, env=self.rust_env())
        agent = Agent(process)
        agent.stderr_thread = threading.Thread(
            target=lambda: [agent.stderr.append(line) for line in process.stderr], daemon=True
        )
        agent.stderr_thread.start()
        try:
            self.report["ready"] = agent.wait_ready()
            for op, fields in [
                ("session.create", {"sessionID": "coding-047"}),
                ("session.prompt", {"sessionID": "coding-047", "itemID": "coding-047-input",
                                    "text": "Read, edit, then check value.txt.", "resume": False}),
                ("session.resume", {"sessionID": "coding-047"}),
                ("session.history", {"sessionID": "coding-047"}),
            ]:
                self.report["operations"].append({"op": op, "reply": agent.send(op, timeout=30, **fields)})
            self.report["shellPidsBeforeClose"] = observe_shell_pids(agent.events, "coding-047")
        finally:
            agent.close()
            self.report.update({"events": agent.events, "stderr": "".join(agent.stderr),
                                "close": agent.close_outcome, "cleanup": observe_agent_cleanup(agent)})

    def test_rust(self):
        try:
            self.rust_run()
        finally:
            self.save("rust")
        self.assertTrue(all(op["reply"].get("ok") for op in self.report["operations"]))
        self.assertEqual(self.report["close"]["method"], "public-close")
        self.assertEqual(self.report["close"]["exit_code"], 0)
        self.assertTrue(self.report["close"]["reply"].get("ok"))
        check_agent_cleanup(self, self.report["cleanup"])
        self.assertEqual(len(self.report["shellPidsBeforeClose"]), 1)
        self.assertFalse(self.report["shellPidsBeforeClose"][0]["exists"])
        events = [event for event in self.report["events"] if event.get("sessionID") == "coding-047"
                  and event.get("event") == "tool.completed"]
        for name in ("read", "edit"):
            matches = [event for event in events if event.get("name") == name
                       and event.get("callID") == "coding-call-" + name]
            self.assertEqual(len(matches), 1, name)
            self.assertEqual(matches[0].get("itemID"), "coding-047-input")
            history = self.report["operations"][-1]["reply"]["result"]["messages"]
            tools = [message for message in history if message.get("role") == "tool"
                     and message.get("tool_call_id") == "coding-call-" + name]
            self.assertEqual(len(tools), 1, name)
            self.assertEqual(tools[0]["content"], matches[0]["content"])
            self.check_model_result(name, matches[0]["content"])
        self.check_rust_shell(events, history)
        self.assertTrue(any(message.get("role") == "assistant" and "CODING_DONE" in (message.get("content") or "")
                            for message in history))
        for request in self.server.requests:
            self.check_coding_tools(request["body"])
        self.check_effects()

    def check_rust_shell(self, events, history):
        call_id = "coding-call-shell"
        starts = [event for event in self.report["events"] if event.get("event") == "tool.started"
                  and event.get("sessionID") == "coding-047" and event.get("name") == "shell"]
        self.assertEqual(len(starts), 1)
        self.assertEqual(starts[0].get("name"), "shell")
        self.assertEqual(starts[0].get("callID"), call_id)
        self.assertEqual(starts[0].get("itemID"), "coding-047-input")
        self.assertIsInstance(starts[0].get("pid"), int)
        completed = [event for event in events if event.get("callID") == call_id]
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0].get("name"), "shell")
        self.assertEqual(completed[0].get("itemID"), "coding-047-input")
        result = json.loads(completed[0]["content"])
        self.assertEqual(result, {"stdout": "CHECK_OK\n", "stderr": "", "exit": 0, "signal": None,
                                  "timedOut": False, "cancelled": False, "truncated": False})
        outputs = [event for event in self.report["events"] if event.get("event") == "tool.output"
                   and event.get("sessionID") == "coding-047" and event.get("callID") == call_id]
        self.assertTrue(all(event.get("name") == "shell" and event.get("itemID") == "coding-047-input"
                            for event in outputs))
        for stream in ("stdout", "stderr"):
            self.assertEqual("".join(event["text"] for event in outputs if event.get("stream") == stream), result[stream])
        tools = [message for message in history if message.get("role") == "tool"
                 and message.get("tool_call_id") == call_id]
        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0]["content"], completed[0]["content"])
        requests = [request for request in self.server.requests
                    if any(message.get("role") == "tool" and message.get("tool_call_id") == call_id
                           for message in request["body"].get("messages", []))]
        self.assertEqual(len(requests), 1)
        messages = requests[0]["body"]["messages"]
        model_results = [message for message in messages if message.get("role") == "tool"
                         and message.get("tool_call_id") == call_id]
        self.assertEqual(len(model_results), 1)
        self.assertEqual(model_results[0]["content"], completed[0]["content"])
        calls = [call for message in messages for call in message.get("tool_calls", []) if call.get("id") == call_id]
        self.assertEqual(len(calls), 1)
        arguments = json.loads(calls[0]["function"]["arguments"])
        self.assertEqual(arguments["command"], """test "$(cat value.txt)" = new && printf 'CHECK_OK\\n'""")
        self.assertEqual(arguments["workdir"], str(self.project))
        self.assertEqual(arguments["timeout"], 5000)
        self.assertEqual(requests[0]["fileHex"], b"new\n".hex())

    def test_rust_policy_guards(self):
        filesystem = self.root / "filesystem.json"
        filesystem.write_text('{"enabled":true}\n')
        network = self.root / "network.json"
        network.write_text(json.dumps({"allow": [
            {"host": "10.77.0.1", "ports": [self.server.server_port], "private": True}
        ]}))
        formatter_log = self.root / "formatter.log"
        formatter_script = self.root / "formatter.py"
        formatter_script.write_text(
            "import os, sys\nfrom pathlib import Path\n"
            "Path(os.environ['FMT_LOG']).write_text('invoked\\n')\n"
            "path = Path(sys.argv[2])\npath.write_bytes(path.read_bytes().upper())\n"
        )
        formatter = self.root / "formatter.json"
        formatter.write_text(json.dumps({"formatter": {".fmt": {
            "command": ["/usr/bin/python3", str(formatter_script), "upper", "$FILE"],
            "extensions": [".fmt"], "environment": {"FMT_LOG": str(formatter_log)}, "disabled": False,
        }}}))
        try:
            for flag, policy in (("--filesystem-policy", filesystem), ("--shell-network-policy", network),
                                 ("--formatter-config", formatter)):
                completed = subprocess.run(
                    [*self.rust_argv(), flag, str(policy)], cwd=self.project,
                    env=self.rust_env(), capture_output=True, text=True, timeout=30,
                )
                self.report["operations"].append({
                    "flag": flag, "exit": completed.returncode, "stdout": completed.stdout,
                    "stderr": completed.stderr, "fileHex": self.fixture.read_bytes().hex(),
                    "providerRequests": len(self.server.requests),
                    "formatterInvoked": formatter_log.exists(),
                    "projectFiles": sorted(path.name for path in self.project.iterdir()),
                })
        finally:
            self.save("policy-guards")
        for result in self.report["operations"]:
            self.assertEqual(result["exit"], 2, result["flag"])
            self.assertIn("INVALID_ARGUMENTS", result["stdout"] + result["stderr"])
            self.assertNotIn('"event":"ready"', result["stdout"].replace(" ", ""))
            self.assertEqual(result["providerRequests"], 0)
            self.assertFalse(result["formatterInvoked"])
            self.assertEqual(result["projectFiles"], ["value.txt"])
            self.assertEqual(result["fileHex"], b"old\n".hex())
        self.assertEqual(sorted(path.name for path in self.project.iterdir()), ["value.txt"])

    def serve_setup(self):
        token = self.serve_token
        env = self.rust_env()
        for key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
            env[key] = str(self.root / key)
            Path(env[key]).mkdir()
        env["OPENCODE_RUST_HTTP_TOKEN"] = token
        argv = [
            os.environ["ROOT_SHELL_RUST_BIN"], "serve", "--db", str(self.root / "owned.sqlite"),
            "--directory", str(self.project), "--base-url",
            f"http://127.0.0.1:{self.server.server_port}/v1", "--model", "fixture-default",
            "--bun", os.environ["ROOT_SHELL_BUN"], "--host", os.environ["ROOT_SHELL_HOST"],
            "--port", "0", "--step-accounting", "logical", "--instructions", "v2",
            "--tool-policy", "coding", "--model-route", "openai-responses",
        ]
        return argv, env, token

    def test_rust_compaction_preserves_coding(self):
        argv, env, token = self.serve_setup()
        session = "coding-047-compact"
        with (self.root / "serve.log").open("wb") as log:
            process = subprocess.Popen(argv, cwd=self.project, env=env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=log, text=True, start_new_session=True)
            base = None
            try:
                deadline = time.monotonic() + 30
                base = None
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError("public serve exited before readiness")
                    if not select.select([process.stdout], [], [], 0.2)[0]:
                        continue
                    line = process.stdout.readline()
                    if not line:
                        break
                    record = json.loads(line)
                    if record.get("event") == "ready" and record.get("url"):
                        base = record["url"].rstrip("/")
                        break
                if not base:
                    raise RuntimeError("public serve did not become ready")

                def command(op, **fields):
                    request_id = uuid.uuid4().hex
                    payload = {"id": request_id, "op": op, **fields}
                    request = urllib.request.Request(
                        base + "/experimental/m2/command", data=json.dumps(payload).encode(),
                        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(request, timeout=30) as response:
                        reply = json.load(response)
                    self.report["operations"].append({"op": op, "reply": reply})
                    if reply.get("id") != request_id or reply.get("ok") is not True:
                        raise RuntimeError("public command failed: " + op)
                    return reply["result"]

                command("session.create", sessionID=session)
                self.server.phase = "before"
                command("session.prompt", sessionID=session, itemID="before-047",
                        text="Prepare coding session.", resume=False)
                command("session.resume", sessionID=session)
                command("session.awaitIdle", sessionID=session)
                self.server.phase = "summary"
                command("session.compact", sessionID=session, itemID="compact-047", delivery="steer")
                command("session.awaitIdle", sessionID=session)
                summary_count = len(self.server.requests)
                self.server.phase = "after"
                command("session.prompt", sessionID=session, itemID="after-047",
                        text="Continue coding session.", resume=False)
                command("session.resume", sessionID=session)
                command("session.awaitIdle", sessionID=session)
                command("session.history", sessionID=session)
                request = urllib.request.Request(
                    base + f"/api/experimental/session/{session}/log?follow=false",
                    headers={"Authorization": "Bearer " + token},
                )
                with urllib.request.urlopen(request, timeout=15) as response:
                    lines = response.read().decode().splitlines()
                self.report["log"] = [json.loads(line[5:].strip()) for line in lines if line.startswith("data:")]
                self.report["summaryCount"] = summary_count
            finally:
                if process.poll() is None:
                    try:
                        if not base:
                            raise RuntimeError("no public close endpoint")
                        request = urllib.request.Request(
                            base + "/experimental/m2/command",
                            data=json.dumps({"id": "close-047", "op": "close"}).encode(),
                            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                        )
                        with urllib.request.urlopen(request, timeout=3) as response:
                            self.report["closeReply"] = json.load(response)
                        process.wait(timeout=5)
                    except (OSError, RuntimeError, subprocess.TimeoutExpired):
                        self.report["forcedCleanup"] = True
                        os.killpg(process.pid, signal.SIGTERM)
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            os.killpg(process.pid, signal.SIGKILL)
                            process.wait(timeout=5)
                process.stdout.close()
                self.report["serviceExit"] = process.poll()
                self.save("compaction")
        self.assertFalse(self.report.get("forcedCleanup", False))
        self.assertTrue(self.report["closeReply"]["ok"])
        self.assertEqual(self.report["serviceExit"], 0)
        starts = [event for event in self.report["log"] if event.get("type") == "session.compaction.started"
                  and event.get("data", {}).get("sessionID") == session]
        ends = [event for event in self.report["log"] if event.get("type") == "session.compaction.ended"
                and event.get("data", {}).get("sessionID") == session]
        failures = [event for event in self.report["log"] if event.get("type") == "session.compaction.failed"
                    and event.get("data", {}).get("sessionID") == session]
        self.assertEqual(len(starts), 1)
        self.assertEqual(len(ends), 1)
        self.assertEqual(failures, [])
        self.assertEqual(starts[0]["data"]["inputID"], "compact-047")
        self.assertEqual(ends[0]["data"]["reason"], "manual")
        self.assertGreater(ends[0]["durable"]["seq"], starts[0]["durable"]["seq"])
        self.assertLess(self.report["log"].index(starts[0]), self.report["log"].index(ends[0]))
        self.assertGreater(self.report["summaryCount"], 1)
        self.assertGreater(len(self.server.requests), self.report["summaryCount"])
        self.assertTrue(any(
            isinstance(item, dict) and item.get("type") == "compaction_trigger"
            for record in self.server.requests[:self.report["summaryCount"]]
            for item in record["body"].get("input", [])
        ), "public compaction request missing")
        for index, record in enumerate(self.server.requests):
            tools = record["body"].get("tools")
            if tools is None and 0 < index < self.report["summaryCount"]:
                continue
            self.check_coding_tools(record["body"])
        self.assertEqual(self.fixture.read_bytes(), b"old\n")
        self.assertTrue(self.report["providerClosed"])

    def test_rust_coding_rejects_tui_compat(self):
        argv, env, _token = self.serve_setup()
        process = subprocess.Popen([*argv, "--tui-compat", "on"], cwd=self.project, env=env,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            stdout, stderr = process.communicate(timeout=30)
            self.report["rejection"] = {
                "exit": process.returncode, "stdout": stdout, "stderr": stderr,
                "providerRequests": len(self.server.requests),
            }
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.communicate(timeout=5)
            self.save("tui-compat")
        self.assertNotEqual(process.returncode, 0)
        self.assertIn("INVALID_ARGUMENTS", stdout + stderr)
        self.assertNotIn('"event":"ready"', stdout.replace(" ", ""))
        self.assertEqual(len(self.server.requests), 0)
        self.assertEqual(self.fixture.read_bytes(), b"old\n")
        self.assertEqual(sorted(path.name for path in self.project.iterdir()), ["value.txt"])

    def original_run(self):
        self.assertEqual(hashlib.sha256(BINARY.read_bytes()).hexdigest(), BINARY_SHA256)
        self.server.original = True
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
            "agents": {"rooth": {"mode": "primary", "model": "rooth/local", "steps": 8},
                       "title": {"disabled": True}},
            "providers": {"rooth": {
                "package": "@opencode/ai/providers/openai-compatible",
                "settings": {"apiKey": "synthetic-rooth-key",
                             "baseURL": f"http://127.0.0.1:{self.server.server_port}/v1",
                             "transport": "http"},
                "models": {"local": {"capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
                                     "limit": {"context": 65536, "output": 256}}},
            }},
        }
        (Path(env["XDG_CONFIG_HOME"]) / "opencode.json").write_text(json.dumps(profile))
        with managed(BINARY, self.project, env, self.root / "original.log") as (process, base):
            try:
                deadline = time.monotonic() + 38
                while True:
                    try:
                        self.report["info"] = public_api(base, env, "/api/info")
                        break
                    except urllib.error.HTTPError as error:
                        if error.code != 503 or time.monotonic() >= deadline:
                            raise
                        time.sleep(0.1)
                location = urllib.parse.urlencode({"location[directory]": str(self.project)})
                self.report["plugins"] = public_api(base, env, "/api/plugin?" + location)
                self.report["models"] = public_api(base, env, "/api/model?" + location)
                created = public_api(base, env, "/api/session", {
                    "agent": "rooth", "model": {"providerID": "rooth", "id": "local"},
                    "location": {"directory": str(self.project)},
                    "permissions": [{"action": "*", "resource": "*", "effect": "allow"}],
                })
                self.report["operations"].append({"op": "create", "reply": created})
                prefix = "/api/session/" + created["data"]["id"]
                prompted = public_api(base, env, prefix + "/prompt",
                                      {"text": "Read, edit, then check value.txt.", "resume": True})
                self.report["operations"].append({"op": "prompt", "reply": prompted})
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    history = public_api(base, env, prefix + "/message?order=asc&limit=100")
                    self.report["history"] = history
                    if any(item.get("type") == "assistant" and item.get("finish") == "stop"
                           for item in history["data"]):
                        break
                    time.sleep(0.1)
            finally:
                self.report["serviceAliveBeforeClose"] = process.poll() is None
        self.report["serviceExit"] = process.poll()

    def test_original(self):
        try:
            self.original_run()
        finally:
            self.save("original")
        self.assertIsNotNone(self.report["serviceExit"])
        parts = [part for item in self.report["history"]["data"]
                 for part in item.get("content", []) if part.get("type") == "tool"]
        for name in ("read", "edit"):
            matches = [part for part in parts if part.get("name") == name]
            self.assertEqual(len(matches), 1, name)
            self.assertEqual(matches[0].get("state", {}).get("status"), "completed", name)
            self.assertEqual(matches[0].get("id"), "coding-call-" + name)
            content = "\n".join(part.get("text", "") for part in matches[0]["state"].get("content", [])
                                if part.get("type") == "text")
            self.check_model_result(name, content)
        self.check_effects()

    def check_model_result(self, name, content):
        expected = {"read": "Read file value.txt, lines 1-1\n1: old",
                    "edit": "Edited value.txt (1 replacement)"}
        self.assertEqual(content, expected[name])
        messages = [message for request in self.server.requests
                    for message in request["body"].get("messages", [])
                    if message.get("role") == "tool" and message.get("tool_call_id") == "coding-call-" + name]
        self.assertTrue(messages, name + " continuation missing")
        self.assertTrue(all(message.get("content") == content for message in messages),
                        name + " continuation differs")

    def check_coding_tools(self, body):
        names = [tool.get("name") or tool.get("function", {}).get("name")
                 for tool in body.get("tools", [])]
        self.assertEqual(names, ["read", "write", "edit", "shell"])

    def check_effects(self):
        self.assertGreaterEqual(len(self.server.requests), 3)
        self.assertEqual(self.server.requests[0]["fileHex"], b"old\n".hex())
        self.assertEqual(self.server.requests[1]["fileHex"], b"old\n".hex())
        self.assertEqual(self.server.requests[2]["fileHex"], b"new\n".hex())
        self.assertEqual(self.fixture.read_bytes(), b"new\n")
        self.assertTrue(self.report["providerClosed"])


class OriginalShellArchiveTests(unittest.TestCase):
    @unittest.skipUnless("E5_048_ORIGINAL_OBSERVATION" in os.environ,
                         "select the saved Original observation with E5_048_ORIGINAL_OBSERVATION")
    def test_original_shell_archive(self):
        report = json.loads(Path(os.environ["E5_048_ORIGINAL_OBSERVATION"]).read_text())
        history = report["history"]["data"]
        parts = [part for item in history for part in item.get("content", [])
                 if part.get("type") == "tool" and part.get("id") == "coding-call-shell"]
        self.assertEqual(len(parts), 1)
        self.assertEqual(parts[0]["name"], "shell")
        state = parts[0]["state"]
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["metadata"]["exit"], 0)
        output = "\n".join(part["text"] for part in state["content"] if part.get("type") == "text")
        self.assertEqual(output, "CHECK_OK\n")
        requests = [request for request in report["requests"]
                    if any(message.get("role") == "tool" and message.get("tool_call_id") == "coding-call-shell"
                           for message in request["body"].get("messages", []))]
        self.assertEqual(len(requests), 1)
        messages = requests[0]["body"]["messages"]
        results = [message for message in messages if message.get("role") == "tool"
                   and message.get("tool_call_id") == "coding-call-shell"]
        self.assertEqual(len(results), 1)
        self.assertIn("CHECK_OK\n", results[0]["content"])
        calls = [call for message in messages for call in message.get("tool_calls", [])
                 if call.get("id") == "coding-call-shell"]
        self.assertEqual(len(calls), 1)
        arguments = json.loads(calls[0]["function"]["arguments"])
        self.assertEqual(arguments["command"], """test "$(cat value.txt)" = new && printf 'CHECK_OK\\n'""")
        self.assertTrue(Path(arguments["workdir"]).is_absolute())
        self.assertEqual(arguments["timeout"], 5000)
        self.assertTrue(any(item.get("type") == "assistant" and item.get("finish") == "stop" for item in history))
        self.assertEqual(report["finalHex"], b"new\n".hex())
        self.assertTrue(report["providerClosed"])
        self.assertIsNotNone(report["serviceExit"])


if __name__ == "__main__":
    unittest.main()
