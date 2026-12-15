"""E5-026 public CLI coverage using an owned fixture and loopback provider."""

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native-shell"))
from test_shell import Agent, Provider, ProviderHandler


KEY = "synthetic-epic5-owned-credential-026"
COMMAND = """printf 'STDOUT_MARK=%s\\n' "$(/usr/bin/cat .credential-fixture)"; printf 'STDERR_MARK=%s\\n' "$(/usr/bin/cat .credential-fixture)" >&2; /usr/bin/sleep 2; exit 7"""


class OwnedHandler(ProviderHandler):
    def do_POST(self):
        with self.server.lock:
            self.server.authorized.append(self.headers.get("Authorization") == "Bearer " + KEY)
        super().do_POST()


class OwnedProvider(Provider):
    def __init__(self):
        # The public shell test transport uses this handler for JSONL-driven SSE.
        import http.server
        http.server.ThreadingHTTPServer.__init__(self, ("127.0.0.1", 0), OwnedHandler)
        self.requests = []
        self.authorized = []
        self.lock = threading.Lock()
        self.command = COMMAND
        self.timeout = 5000
        self.workdir = ""


class OwnedCredentialTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="epic5-026-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project_temp = tempfile.TemporaryDirectory(
            prefix="epic5-026-", dir=os.environ["ROOT_SHELL_PROJECT_DIR"]
        )
        self.addCleanup(self.project_temp.cleanup)
        self.project = Path(self.project_temp.name).resolve()
        self.fixture = self.project / ".credential-fixture"
        self.fixture.write_text(KEY)
        self.fixture.chmod(0o600)
        self.artifacts = Path(os.environ["ROOT_SHELL_ARTIFACT_DIR"])
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.root),
            "TMPDIR": str(self.root),
            "OPENROUTER_API_KEY": KEY,
        }
        self.server = OwnedProvider()
        self.server.workdir = str(self.project)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_provider)
        self.agent = None
        self.observed = {}

    def stop_provider(self):
        if self.thread.is_alive():
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(timeout=5)

    def argv(self, policy):
        return [
            os.environ["ROOT_SHELL_RUST_BIN"], "agent",
            "--db", str(self.root / "owned.sqlite"),
            "--directory", str(self.project),
            "--base-url", f"http://127.0.0.1:{self.server.server_port}/v1",
            "--model", "fixture", "--bun", os.environ["ROOT_SHELL_BUN"],
            "--host", os.environ["ROOT_SHELL_HOST"],
            "--step-accounting", "logical", "--restart-recovery", "managed",
            "--tool-policy", policy, "--max-steps", "4", "--timeout-ms", "5000",
            "--allow-provider-env", "OPENROUTER_API_KEY",
        ]

    def save(self, name):
        # Keep the observed public data while removing the fixture credential from artifacts.
        data = json.dumps(self.observed, indent=2).replace(KEY, "[redacted]")
        (self.artifacts / name).write_text(data + "\n")

    def test_shell_owned_credential(self):
        process = subprocess.Popen(
            self.argv("shell"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, bufsize=1, env=self.env,
        )
        agent = Agent(process)
        agent.stderr_thread = threading.Thread(
            target=lambda: [agent.stderr.append(line) for line in process.stderr],
            daemon=True,
        )
        agent.stderr_thread.start()
        try:
            self.observed["ready"] = agent.wait_ready()
            self.observed["create"] = agent.send("session.create", sessionID="owned-026")
            self.observed["prompt"] = agent.send(
                "session.prompt", sessionID="owned-026", itemID="owned-026-input",
                text="run", resume=False,
            )
            self.observed["resume"] = agent.send("session.resume", sessionID="owned-026", timeout=15)
            self.observed["history"] = agent.send("session.history", sessionID="owned-026")
            self.observed["nextPrompt"] = agent.send(
                "session.prompt", sessionID="owned-026", itemID="owned-026-next",
                text="continue", resume=False,
            )
            self.observed["nextResume"] = agent.send("session.resume", sessionID="owned-026", timeout=15)
            self.observed["nextHistory"] = agent.send("session.history", sessionID="owned-026")
        finally:
            agent.close()
            self.stop_provider()
            self.observed.update({
                "events": agent.events, "stderr": "".join(agent.stderr),
                "close": agent.close_outcome, "requests": self.server.requests,
                "bearerMatches": self.server.authorized,
                "fixtureUnchanged": self.fixture.read_bytes() == KEY.encode(),
                "fixtureMode": stat.S_IMODE(self.fixture.stat().st_mode),
                "providerStopped": not self.thread.is_alive() and self.server.fileno() == -1,
            })
            self.save("e5-026-shell.json")

        self.assertEqual(self.observed["ready"], {"event": "ready", "protocol": "m2a/2"})
        for operation in ("create", "prompt", "resume", "history", "nextPrompt", "nextResume", "nextHistory"):
            self.assertTrue(self.observed[operation]["ok"], operation)
        self.assertTrue(self.server.authorized)
        self.assertTrue(all(self.server.authorized), "local provider authorization mismatch")
        self.assertTrue(KEY not in self.observed["stderr"], "credential in service stderr")
        self.assertTrue(self.observed["fixtureUnchanged"])
        self.assertEqual(self.observed["fixtureMode"], 0o600)
        events = [event for event in agent.events if event.get("sessionID") == "owned-026"]
        completed = [event for event in events if event.get("event") == "tool.completed"]
        self.assertEqual(len(completed), 1)
        completed = completed[0]
        self.assertEqual(completed["name"], "shell")
        self.assertEqual(completed["itemID"], "owned-026-input")
        call_id = completed["callID"]
        starts = [event for event in events if event.get("event") == "tool.started" and event.get("callID") == call_id]
        self.assertEqual(len(starts), 1)
        self.assertEqual(starts[0]["itemID"], "owned-026-input")
        outputs = [event for event in events if event.get("event") == "tool.output" and event.get("callID") == call_id]
        self.assertTrue(outputs)
        self.assertTrue(all(event.get("name") == "shell" and event.get("itemID") == "owned-026-input" for event in outputs))
        expected = {
            "stdout": f"STDOUT_MARK={KEY}\n", "stderr": f"STDERR_MARK={KEY}\n",
            "exit": 7, "signal": None, "timedOut": False, "cancelled": False, "truncated": False,
        }
        self.assertTrue(json.loads(completed["content"]) == expected, "shell result mismatch")
        for stream in ("stdout", "stderr"):
            self.assertTrue("".join(event["text"] for event in outputs if event.get("stream") == stream) == expected[stream],
                            f"{stream} event mismatch")
        history_tools = [message for message in self.observed["history"]["result"]["messages"]
                         if message.get("role") == "tool" and message.get("tool_call_id") == call_id]
        self.assertEqual(len(history_tools), 1)
        self.assertTrue(history_tools[0]["content"] == completed["content"], "history tool result mismatch")
        requests = [request for request in self.server.requests
                    if next((message.get("content") for message in reversed(request.get("messages", []))
                             if message.get("role") == "user"), None) == "run"
                    and any(message.get("role") == "tool" and message.get("tool_call_id") == call_id
                            for message in request.get("messages", []))]
        self.assertEqual(len(requests), 1)
        continuation = [message for message in requests[0]["messages"]
                        if message.get("role") == "tool" and message.get("tool_call_id") == call_id]
        self.assertEqual(len(continuation), 1)
        self.assertTrue(all(message["content"] == completed["content"] for message in continuation), "continuation result mismatch")
        self.assertTrue(any(message.get("role") == "assistant" and "NEXT_DONE" in (message.get("content") or "")
                            for message in self.observed["nextHistory"]["result"]["messages"]))
        self.assertTrue(self.observed["providerStopped"])
        self.assertFalse(agent.reader_thread.is_alive())
        self.assertFalse(agent.stderr_thread.is_alive())
        self.assertEqual(agent.close_outcome["method"], "public-close")
        self.assertEqual(agent.close_outcome["exit_code"], 0)

    def test_invalid_policy_diagnostic(self):
        before = {path.name: (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
                  for path in self.project.iterdir()}
        result = subprocess.run(self.argv("invalid"), input="", capture_output=True,
                                text=True, env=self.env, timeout=30)
        after = {path.name: (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
                 for path in self.project.iterdir()}
        self.observed = {"exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
                         "fixtureUnchanged": before == after, "providerRequests": len(self.server.requests)}
        self.save("e5-026-diagnostic.json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("error: INVALID_ARGUMENTS", result.stderr)
        self.assertTrue(KEY not in result.stderr, "credential in diagnostic stderr")
        self.assertTrue(KEY not in result.stdout, "credential in diagnostic stdout")
        self.assertTrue(self.observed["fixtureUnchanged"])
        self.assertEqual(self.observed["providerRequests"], 0)
