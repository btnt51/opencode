"""Public stdio MCP catalog and policy checks."""

import hashlib
import http.server
import json
import os
import queue
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path


FIXTURE_SHA256 = "4646b390983bd28c10e1d15c1ec4bdf5502bf2e0fc2eccc8e9a044c1695856d2"
FINAL_TEXT = "MCP_LIST_DONE"
INSTRUCTIONS = "Local echo catalog marker."
EXPECTED_FUNCTION = {
    "name": "echo_echo",
    "description": "Return one message.",
    "parameters": {
        "type": "object",
        "properties": {"message": {"type": "string", "description": "Catalog message"}},
        "required": ["message"],
    },
    "strict": False,
}


class ModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        super().__init__(("127.0.0.1", 0), ModelHandler)


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        with self.server.lock:
            self.server.requests.append({"path": self.path, "body": body})
        model = body.get("model", "fixture-model")
        first = {
            "id": "mcp-stdio-list-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": FINAL_TEXT},
                         "finish_reason": None}],
        }
        terminal = {
            "id": "mcp-stdio-list-model",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        }
        payload = (b"data: " + json.dumps(first).encode() + b"\n\n" + b"data: "
                   + json.dumps(terminal).encode() + b"\n\n" + b"data: [DONE]\n\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()


class JsonlAgent:
    def __init__(self, process):
        self.process = process
        self.frames = []
        self.pending = queue.Queue()
        self.backlog = []
        self.errors = []
        self.eof = threading.Event()
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        try:
            for line in self.process.stdout:
                try:
                    frame = json.loads(line.decode("utf-8"))
                    self.frames.append(frame)
                    self.pending.put(frame)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self.errors.append("non-JSONL stdout record")
                    return
        finally:
            self.eof.set()

    def send(self, request, timeout=30):
        self.process.stdin.write(json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + timeout
        for index, frame in enumerate(self.backlog):
            if frame.get("id") == request["id"]:
                return self.backlog.pop(index)
        while time.monotonic() < deadline:
            try:
                frame = self.pending.get(timeout=min(0.1, max(0, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if frame.get("id") == request["id"]:
                return frame
            self.backlog.append(frame)
        raise AssertionError("Agent JSONL reply did not arrive before deadline")

    def event(self, predicate, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for index, frame in enumerate(self.backlog):
                if predicate(frame):
                    return self.backlog.pop(index)
            try:
                frame = self.pending.get(timeout=min(0.1, max(0, deadline - time.monotonic())))
            except queue.Empty:
                if self.eof.is_set():
                    break
                continue
            if predicate(frame):
                return frame
            self.backlog.append(frame)
        raise AssertionError("Agent JSONL event did not arrive before deadline")


class MCPStdioListTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-mcp-stdio-list-")
        self.root = Path(self.temp.name).resolve()
        self.process = None
        self.jsonl = None
        self.provider = ModelServer()
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=2)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=3)
        if self.jsonl is not None:
            self.jsonl.thread.join(timeout=2)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(
                self.json_types_equal(expected[key], actual[key]) for key in expected
            )
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(
                self.json_types_equal(left, right) for left, right in zip(expected, actual)
            )
        return expected == actual

    def bridge_profiles(self, tmp):
        profiles = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                profiles.append(path)
        return profiles

    def close_agent(self, tmp):
        self.assertIsNone(self.process.poll(), "Agent exited before close")
        profiles = self.bridge_profiles(tmp)
        self.assertTrue(profiles, "no bridge profile was observed before close")
        started = time.monotonic()
        deadline = started + 10
        close_response = self.jsonl.send({"id": "close", "op": "close"},
                                         timeout=max(0, deadline - time.monotonic()))
        self.assertTrue(self.json_types_equal(close_response, {"id": "close", "ok": True, "result": None}),
                        "Agent close response mismatch")
        self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        self.jsonl.thread.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.jsonl.thread.is_alive(), "Agent stdout reader did not reach EOF")
        self.assertFalse(self.jsonl.errors, "Agent JSONL reader reported invalid output")
        while time.monotonic() < deadline:
            if not self.bridge_profiles(tmp) and all(not profile.exists() for profile in profiles):
                break
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.assertTrue(not self.bridge_profiles(tmp) and all(not profile.exists() for profile in profiles),
                        "bridge profile remained after close")
        self.assertLessEqual(time.monotonic() - started, 10, "Agent close exceeded ten seconds")
        self.assertEqual(sum(frame.get("id") == "close" for frame in self.jsonl.frames),
                         1, "Agent emitted duplicate close replies")
        return self.jsonl.frames

    def run_profile(self, case, *, policy_allow, config_location="outside", config_external=True,
                    sandbox_allow=False, project_config=False, positive=False, policy_flag=True,
                    external_servers_empty=False, server_cwd=None):
        outer = self.root / case
        root = outer / "project"
        control = outer / "control"
        home, xdg_config, xdg_data, xdg_cache, xdg_state, tmp = [
            control / name for name in ("home", "xdg-config", "xdg-data", "xdg-cache", "xdg-state", "tmp")
        ]
        for path in (root, control, home, xdg_config, xdg_data, xdg_cache, xdg_state, tmp):
            path.mkdir(parents=True, exist_ok=True)
        if server_cwd is not None:
            server_cwd.mkdir(parents=True, exist_ok=True)

        fixture_source = self.required_path("OPENCODE_TEST_MCP_STDIO_FIXTURE")
        python = self.required_path("OPENCODE_TEST_MCP_STDIO_PYTHON")
        fixture_bytes = fixture_source.read_bytes()
        self.assertEqual(hashlib.sha256(fixture_bytes).hexdigest(), FIXTURE_SHA256,
                         "provided catalog fixture SHA-256 mismatch")
        catalog = root / "catalog-server.py"
        catalog.write_bytes(fixture_bytes)
        self.assertEqual(catalog.read_bytes(), fixture_bytes, "catalog fixture copy changed during setup")

        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        database = control / "session.sqlite"
        instructions = control / "instructions"
        instructions.mkdir()
        policy = control / "policy.json"
        policy.write_text(json.dumps({"enabled": True, "allow": ["echo"] if policy_allow else []}),
                          encoding="utf-8")
        permissions = control / "permissions.json"
        permissions.write_text(json.dumps({
            "projectID": "p",
            "agentRules": [{"action": "echo_echo", "resource": "*", "effect": "allow"}],
        }), encoding="utf-8")

        mcp_config = {
            "servers": {"echo": {
                "type": "local",
                "command": [str(python), str(catalog)],
                "cwd": str(server_cwd or root),
                "environment": {"MCP_CATALOG_MARKER": "local-catalog"},
                "codemode": False,
                "protocol": "legacy",
            }},
        }
        config = {"mcp": mcp_config}
        if sandbox_allow:
            config["sandbox"] = {"enabled": True, "network": {"tools": "none", "mcp": {"allow": ["echo"]}}}
        external_config = control / "config.json"
        external_config_value = {"mcp": {"servers": {}}} if external_servers_empty else config
        external_config.write_text(json.dumps(external_config_value), encoding="utf-8")
        project_path = root / "opencode.json"
        if project_config or config_location == "root":
            project_config_value = config
            if not policy_allow:
                project_config_value = {
                    **config,
                    "sandbox": {"enabled": True, "network": {"tools": "none", "mcp": {"allow": ["echo"]}}},
                }
            project_path.write_text(json.dumps(project_config_value), encoding="utf-8")

        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "XDG_STATE_HOME": str(xdg_state),
            "TMPDIR": str(tmp),
            "MCP_CATALOG_PRIVATE": "must-not-inherit",
        }
        if config_external:
            env["OPENCODE_CONFIG"] = str(project_path if config_location == "root" else external_config)

        base_url = "http://127.0.0.1:" + str(self.provider.server_address[1]) + "/v1"
        command = [
            str(binary), "agent", "--db", str(database), "--directory", str(root),
            "--base-url", base_url, "--model", "fixture-model", "--bun", str(bun), "--host", str(host),
            "--step-accounting", "logical", "--instructions", "v2",
            "--instruction-config", str(instructions), "--permission-config", str(permissions),
            "--tool-policy", "auto", "--max-steps", "2", "--timeout-ms", "10000",
        ]
        if policy_flag:
            command.extend(["--mcp-policy", str(policy)])
        self.process = subprocess.Popen(
            command, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        self.jsonl = JsonlAgent(self.process)
        ready = self.jsonl.event(lambda frame: frame.get("event") == "ready", timeout=70)
        self.assertTrue(self.json_types_equal(ready, {"event": "ready", "protocol": "m2a/2"}),
                        "Agent ready event mismatch")

        session_id = "mcp-stdio-list-" + case
        item_id = session_id + "-item"
        created = self.jsonl.send({"id": "create", "op": "session.create", "sessionID": session_id})
        self.assertTrue(created.get("ok") is True, "Session creation failed")
        prompt = self.jsonl.send({
            "id": "prompt",
            "op": "session.prompt",
            "sessionID": session_id,
            "itemID": item_id,
            "text": "Reply with MCP_LIST_DONE and do not call tools.",
            "resume": True,
        })
        self.assertTrue(prompt.get("ok") is True, "Session prompt was not accepted")
        completed = self.jsonl.event(
            lambda frame: frame.get("event") == "execution.completed"
            and frame.get("sessionID") == session_id and frame.get("itemID") == item_id,
            timeout=30,
        )
        self.assertEqual(completed.get("steps"), 1, "synthetic model request did not complete in one step")
        with self.provider.lock:
            requests = list(self.provider.requests)
        self.assertEqual(len(requests), 1, "synthetic model request count mismatch")
        self.assertEqual(requests[0]["path"], "/v1/chat/completions")
        body = requests[0]["body"]
        messages_text = json.dumps(body.get("messages", []), ensure_ascii=False)
        if positive:
            self.assertIn(INSTRUCTIONS, messages_text, "catalog instructions were absent from model input")
            tools = body.get("tools", [])
            functions = [tool.get("function", tool) for tool in tools
                         if tool.get("function", tool).get("name") == "echo_echo"]
            self.assertEqual(len(functions), 1, "echo_echo catalog schema is missing or duplicated")
            function = functions[0]
            self.assertEqual(function.get("name"), EXPECTED_FUNCTION["name"])
            self.assertEqual(function.get("description"), EXPECTED_FUNCTION["description"])
            self.assertTrue(self.json_types_equal(function.get("parameters"), EXPECTED_FUNCTION["parameters"]),
                            "echo_echo parameter schema mismatch")
            self.assertIs(function.get("strict"), False, "echo_echo strict flag mismatch")
        else:
            self.assertNotIn(INSTRUCTIONS, messages_text, "disabled catalog instructions reached the model")
            self.assertFalse(any(tool.get("function", tool).get("name") == "echo_echo"
                                 for tool in body.get("tools", [])),
                             "disabled echo_echo tool reached the model")

        catalog_events = root / "catalog-events.jsonl"
        outside_events = (server_cwd / "catalog-events.jsonl") if server_cwd is not None else None
        if positive:
            expected_network = os.readlink("/proc/self/ns/net")
        else:
            self.assertFalse(catalog_events.exists(), "disabled stdio catalog process unexpectedly started")
            if outside_events is not None:
                self.assertFalse(outside_events.exists(), "disabled catalog wrote in external cwd")

        frames = self.close_agent(tmp)
        if positive:
            self.assertTrue(catalog_events.is_file(), "catalog server did not write its event journal")
            records = [json.loads(line) for line in catalog_events.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([record.get("event") for record in records],
                             ["start", "received", "received", "received", "eof"],
                             "catalog event sequence mismatch")
            start = records[0]
            self.assertEqual(start.get("cwd"), str(root), "catalog server cwd mismatch")
            self.assertEqual(start.get("marker"), "local-catalog", "catalog marker mismatch")
            self.assertIs(start.get("inherited"), False, "private parent environment leaked to catalog process")
            self.assertNotEqual(start.get("network"), expected_network,
                                "stdio catalog process did not receive a separate network namespace")
            self.assertEqual([record.get("method") for record in records[1:-1]],
                             ["initialize", "notifications/initialized", "tools/list"],
                             "stdio MCP handshake sequence mismatch")
            self.assertFalse(any(record.get("method") == "tools/call" for record in records),
                             "synthetic model unexpectedly called echo")
        else:
            self.assertFalse(catalog_events.exists(), "disabled stdio catalog started during shutdown")
            if outside_events is not None:
                self.assertFalse(outside_events.exists(), "disabled catalog wrote in external cwd during shutdown")

        for source, copied in ((fixture_source, catalog),):
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), FIXTURE_SHA256,
                             "provided catalog fixture changed during run")
            self.assertEqual(copied.read_bytes(), fixture_bytes, "catalog fixture copy changed during run")
        self.assertEqual(sum(frame.get("id") == "close" for frame in frames), 1,
                         "Agent emitted duplicate close responses")
        return frames

    def test_positive_stdio_catalog_visible_under_isolated_network_namespace(self):
        self.run_profile("positive", policy_allow=True, sandbox_allow=True, positive=True)

    def test_external_policy_deny_overrides_project_enablement(self):
        self.run_profile("policy-deny", policy_allow=False, project_config=True)

    def test_sandbox_allow_without_mcp_policy_does_not_launch_catalog(self):
        self.run_profile("missing-policy", policy_allow=True, sandbox_allow=True, policy_flag=False)

    def test_explicit_config_inside_root_does_not_launch_catalog(self):
        self.run_profile("config-in-root", policy_allow=True, config_location="root")

    def test_project_config_without_explicit_config_does_not_launch_catalog(self):
        self.run_profile("project-config-only", policy_allow=True, config_external=False, project_config=True)

    def test_external_empty_mcp_config_does_not_import_project_server(self):
        self.run_profile("external-empty", policy_allow=True, external_servers_empty=True, project_config=True)

    def test_catalog_cwd_outside_root_is_not_trusted(self):
        outer = self.root / "external-cwd"
        self.run_profile("external-cwd", policy_allow=True, sandbox_allow=True,
                         server_cwd=outer / "cwd")


if __name__ == "__main__":
    unittest.main()
