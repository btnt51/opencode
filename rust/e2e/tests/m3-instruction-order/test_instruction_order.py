"""Public JSONL/HTTP test for initial instruction ordering."""

import hashlib
import json
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path


NATIVE_TESTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(NATIVE_TESTS))
from test_native_instructions import NativeGateProvider


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_port(port, process, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise AssertionError("Everything fixture exited before becoming ready")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=.1):
                return
        except OSError:
            time.sleep(.05)
    raise TimeoutError("Everything fixture did not become ready")


class InstructionOrderTests(unittest.TestCase):
    def test_all_seven_initial_primary_order(self):
        binary = os.environ.get("OPENCODE_TEST_BIN")
        bun = os.environ.get("OPENCODE_TEST_BUN", shutil.which("bun"))
        bridge_host = os.environ.get("OPENCODE_TEST_BRIDGE_HOST")
        node = os.environ.get("OPENCODE_TEST_NODE24")
        everything = os.environ.get("OPENCODE_TEST_EVERYTHING_BIN")
        if not all((binary, bun, bridge_host, node, everything)):
            self.fail("Coordinator must supply test binaries, bridge host and Node 24")

        with tempfile.TemporaryDirectory(prefix="m3-instruction-order-") as temp:
            root = Path(temp)
            project = root / "project"
            project.mkdir()
            (project / ".git").mkdir()
            (project / "AGENTS.md").write_text("ORDER-DISCOVERY-019\n", encoding="utf-8")
            (project / "order-docs").mkdir()
            profile = {
                "mcp": {"servers": {"echo": {
                    "type": "remote",
                    "url": "__MCP_URL__",
                    "codemode": True,
                    "oauth": False,
                    "protocol": "legacy",
                }}},
                "references": {"orderdocs": {
                    "path": "./order-docs",
                    "description": "ORDER-REFERENCE-019",
                }},
            }
            instruction_config = root / "instruction-config"
            instruction_config.mkdir()
            permission_config = root / "permission-config.json"
            permission_config.write_text(json.dumps({"projectID": "p", "agentRules": [
                {"action": "*", "resource": "*", "effect": "deny"},
                {"action": "skill", "resource": "*", "effect": "allow"},
                {"action": "execute", "resource": "*", "effect": "allow"},
                {"action": "echo_echo", "resource": "*", "effect": "allow"},
            ]}), encoding="utf-8")

            everything_port = free_port()
            fixture_env = {
                "PATH": f"{Path(node).parent}:/usr/bin:/bin",
                "HOME": str(root), "TMPDIR": str(root),
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_DATA_HOME": str(root / "data"),
                "XDG_CACHE_HOME": str(root / "cache"),
                "XDG_STATE_HOME": str(root / "state"),
                "HOST": "127.0.0.1", "PORT": str(everything_port),
            }
            fixture = subprocess.Popen([node, everything, "streamableHttp"], cwd=project,
                                       env=fixture_env, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL)
            provider = None
            agent = None
            process = None
            try:
                wait_port(everything_port, fixture)
                profile["mcp"]["servers"]["echo"]["url"] = f"http://127.0.0.1:{everything_port}/mcp"
                (project / "opencode.json").write_text(json.dumps(profile), encoding="utf-8")
                provider = NativeGateProvider(mode="normal")

                args = [binary, "agent", "--db", str(root / "agent.sqlite"), "--directory", str(project),
                        "--base-url", provider.base_url, "--model", "fixture-model", "--bun", bun,
                        "--host", bridge_host, "--timeout-ms", "10000", "--tool-policy", "auto",
                        "--max-steps", "2", "--step-accounting", "logical", "--instructions", "v2",
                        "--instruction-config", str(instruction_config), "--permission-config", str(permission_config)]
                agent_env = {
                    "PATH": f"{Path(bun).parent}:/usr/bin:/bin", "HOME": str(root), "TMPDIR": str(root),
                    "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data"),
                    "XDG_CACHE_HOME": str(root / "cache"), "XDG_STATE_HOME": str(root / "state"),
                }
                process = subprocess.Popen(args, cwd=project, env=agent_env, stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                           text=True, bufsize=1)
                output = queue.Queue()
                messages = []

                def read_output():
                    for line in process.stdout:
                        try:
                            output.put(json.loads(line))
                        except json.JSONDecodeError:
                            continue

                reader = threading.Thread(target=read_output, daemon=True)
                reader.start()

                def command(identifier, op, **fields):
                    request = {"id": identifier, "op": op, **fields}
                    process.stdin.write(json.dumps(request) + "\n")
                    process.stdin.flush()
                    deadline = time.monotonic() + 60
                    while time.monotonic() < deadline:
                        message = output.get(timeout=max(.01, deadline - time.monotonic()))
                        messages.append(message)
                        if message.get("id") == identifier:
                            self.assertIs(message.get("ok"), True, f"{op} must succeed")
                            return message
                    self.fail(f"No correlated JSONL reply for {identifier}")

                session_id = f"instruction-order-session-{time.monotonic_ns()}"
                item_id = f"instruction-order-item-{time.monotonic_ns()}"
                command("create", "session.create", sessionID=session_id)
                command("entry", "session.instructions.entry.put", sessionID=session_id,
                        key="test", value="ORDER-ENTRY-019")
                command("prompt", "session.prompt", sessionID=session_id, itemID=item_id,
                        text="Return a short response without using tools.", resume=True)
                request_started = datetime.now().astimezone()
                request = provider.wait_request(1, timeout=75)
                request_finished = datetime.now().astimezone()
                command("idle", "session.awaitIdle", sessionID=session_id)
                history = command("history", "session.history", sessionID=session_id).get("result", {})
                execution = history.get("lastExecution", {})
                self.assertEqual(execution.get("itemID"), item_id)
                self.assertEqual(execution.get("status"), "completed")
                command("close", "close")
                process.wait(timeout=5)
                self.assertEqual(process.returncode, 0, "agent must exit cleanly after close")
                reader.join(timeout=2)

                self.assertEqual(len(provider.requests), 1)
                self.assertEqual(request.get("method"), "POST")
                self.assertTrue(request.get("url", "").endswith("/v1/chat/completions"))
                serialized_request = json.loads(request["body"])
                self.assertEqual(request, provider.requests[0])
                contents = []
                for message in serialized_request.get("messages", []):
                    if message.get("role") in {"system", "developer"}:
                        content = message.get("content")
                        if isinstance(content, str):
                            contents.append(content)
                        elif isinstance(content, list):
                            contents.extend(part["text"] for part in content
                                            if isinstance(part, dict) and isinstance(part.get("text"), str))
                system = "\n".join(contents)
                required = [
                    ("code_mode", "# Code Mode"),
                    ("mcp_instructions", "<mcp_instructions>"),
                    ("references", "<available_references>"),
                    ("skills", "<available_skills>"),
                    ("instructions", "Instructions from"),
                    ("date", "Today's date:"),
                    ("environment", "<env>"),
                    ("context", '<context key="test">'),
                ]
                offsets = {}
                for family, anchor in required:
                    if family == "code_mode":
                        matches = list(re.finditer(r"(?m)^# Code Mode$", system))
                        self.assertEqual(len(matches), 1, "Code Mode heading must occur once as a whole line")
                        offset = matches[0].start()
                    else:
                        self.assertEqual(system.count(anchor), 1, f"instruction block must occur once: {family}")
                        offset = system.find(anchor)
                    if offsets:
                        self.assertGreater(offset, offsets[list(offsets)[-1]],
                                           f"instruction block must be ordered: {family}")
                    self.assertGreaterEqual(offset, 0, f"missing or out-of-order instruction block: {family}")
                    offsets[family] = offset
                blocks = {
                    family: system[offset: (offsets[required[index + 1][0]]
                                            if index + 1 < len(required) else len(system))]
                    for index, (family, _) in enumerate(required)
                    for offset in [offsets[family]]
                }
                self.assertIn("tools.echo.echo", blocks["code_mode"])
                self.assertIn("echo", blocks["mcp_instructions"])
                self.assertIn("execute", blocks["mcp_instructions"])
                self.assertIn('tools["echo"]', blocks["mcp_instructions"])
                self.assertIn("orderdocs", blocks["references"])
                self.assertIn(str((project / "order-docs").resolve()), blocks["references"])
                self.assertIn("ORDER-REFERENCE-019", blocks["references"])
                self.assertIn("opencode", blocks["skills"])
                self.assertIn("report", blocks["skills"])
                self.assertIn(str((project / "AGENTS.md").resolve()), blocks["instructions"])
                self.assertIn("ORDER-DISCOVERY-019", blocks["instructions"])
                self.assertEqual(system.count("Today's date:"), 1)
                date_candidates = {request_started.strftime("%a %b %d %Y"),
                                   request_finished.strftime("%a %b %d %Y")}
                self.assertTrue(any(date in blocks["date"] for date in date_candidates),
                                "Today's date must fall within the request interval")
                self.assertIn(str(project.resolve()), blocks["environment"])
                self.assertGreaterEqual(blocks["environment"].count(str(project.resolve())), 2,
                                        "environment block must include working directory and root")
                self.assertIn("ORDER-ENTRY-019", blocks["context"])

                receipt_path = os.environ.get("OPENCODE_ORDER_RECEIPT")
                if receipt_path:
                    Path(receipt_path).write_text(json.dumps({
                        "offsets": offsets,
                        "sha256": hashlib.sha256(request["body"].encode("utf-8")).hexdigest(),
                        "request_counts": {"total": len(provider.requests), "initial_primary": 1},
                    }, sort_keys=True), encoding="utf-8")
            finally:
                if process and process.poll() is None:
                    process.kill()
                    process.wait(timeout=2)
                if process and process.stdin and not process.stdin.closed:
                    process.stdin.close()
                if process and process.stdout and not process.stdout.closed:
                    process.stdout.close()
                if provider:
                    provider.close()
                if fixture.poll() is None:
                    fixture.terminate()
                    try:
                        fixture.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        fixture.kill()
                        fixture.wait(timeout=2)
