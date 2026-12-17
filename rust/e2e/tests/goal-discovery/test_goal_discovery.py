"""Public HTTP checks for goal command discovery and RPC registration."""

import base64
import http.server
import json
import os
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


BUILTIN_DESCRIPTION = "keep working until an objective is met [pause|resume|clear]"
CUSTOM_GOAL = {"template": "CUSTOM_GOAL\n", "description": "CUSTOM_GOAL"}
PROFILES = (
    {"name": "builtin-default", "plugins": None, "custom": False, "description": BUILTIN_DESCRIPTION, "rpc": True},
    {"name": "deny-goal", "plugins": ["-opencode.goal"], "custom": False, "description": None, "rpc": False},
    {"name": "deny-then-allow-goal", "plugins": ["-opencode.goal", "opencode.goal"], "custom": False, "description": BUILTIN_DESCRIPTION, "rpc": True},
    {"name": "allow-then-deny-goal", "plugins": ["opencode.goal", "-opencode.goal"], "custom": False, "description": None, "rpc": False},
    {"name": "deny-all", "plugins": ["-*"], "custom": False, "description": None, "rpc": False},
    {"name": "deny-all-then-goal", "plugins": ["-*", "opencode.goal"], "custom": False, "description": BUILTIN_DESCRIPTION, "rpc": True},
    {"name": "deny-opencode-then-goal", "plugins": ["-opencode.*", "opencode.goal"], "custom": False, "description": BUILTIN_DESCRIPTION, "rpc": True},
    {"name": "deny-plugin-command-custom", "plugins": ["-opencode.goal", "-opencode.command"], "custom": True, "description": "CUSTOM_GOAL", "rpc": False},
    {"name": "deny-config-command", "plugins": ["-opencode.config.command"], "custom": True, "description": BUILTIN_DESCRIPTION, "rpc": True},
    {"name": "custom-command-default", "plugins": None, "custom": True, "description": "CUSTOM_GOAL", "rpc": True},
)
CHAT_RESPONSE = (
    'data: {"id":"chatcmpl-goal-discovery","object":"chat.completion.chunk",'
    '"choices":[{"index":0,"delta":{"content":"GOAL_DISCOVERY_OK"},"finish_reason":null}]}\n\n'
    'data: {"id":"chatcmpl-goal-discovery","object":"chat.completion.chunk",'
    '"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
    'data: [DONE]\n\n'
)


class ProviderState:
    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        self.errors = []


def provider_handler(state):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                if self.path != "/v1/chat/completions":
                    raise AssertionError("unexpected provider path")
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                tools = body.get("tools", [])
                names = {item.get("function", {}).get("name") for item in tools if isinstance(item, dict)}
                if "read" not in names or "goal" in names:
                    raise AssertionError("goal prompt tool list must contain read and exclude goal")
                with state.lock:
                    state.requests.append(body)
                    if len(state.requests) != 1:
                        raise AssertionError("only the base profile may call the model")
                response = CHAT_RESPONSE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)
            except Exception as error:
                with state.lock:
                    state.errors.append(str(error))
                try:
                    self.send_error(500)
                except OSError:
                    pass

        def log_message(self, format, *args):
            return

    return Handler


class GoalDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-goal-discovery-")
        self.root = Path(self.temp.name).resolve()
        self.provider_state = ProviderState()
        self.provider = http.server.ThreadingHTTPServer(("127.0.0.1", 0), provider_handler(self.provider_state))
        self.provider.daemon_threads = True
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.processes = []

    def tearDown(self):
        for process in self.processes:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=2)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=3)
            if process.stdout:
                process.stdout.close()
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=3)
        self.temp.cleanup()

    def auth(self, token):
        encoded = base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")
        return "Basic " + encoded

    def api(self, base, token, path, body=None, timeout=10, deadline=None):
        if deadline is not None:
            timeout = deadline - time.monotonic()
            self.assertGreater(timeout, 0, "registration deadline elapsed before request")
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": self.auth(token)}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = Request(base + path, data=data, method="POST" if data is not None else "GET", headers=headers)
        try:
            with urlopen(request, timeout=timeout) as response:
                status = response.status
                payload = response.read()
        except HTTPError as error:
            status = error.code
            payload = error.read()
        if deadline is not None:
            self.assertLessEqual(time.monotonic(), deadline, "registration response arrived after deadline")
        return status, json.loads(payload)

    def command(self, server, body, timeout=10):
        request = Request(
            server["url"] + "/experimental/m2/command",
            data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"Authorization": "Bearer " + server["token"], "Content-Type": "application/json"},
        )
        with urlopen(request, timeout=timeout) as response:
            self.assertEqual(response.status, 200)
            value = json.loads(response.read())
        self.assertEqual(value.get("id"), body["id"])
        self.assertIs(value.get("ok"), True)
        self.assertIn("result", value)
        return value["result"]

    def ready_url(self, process, timeout=70):
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        buffer = bytearray()
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                if not selector.select(max(0, deadline - time.monotonic())):
                    break
                buffer.extend(os.read(process.stdout.fileno(), 4096))
                newline = buffer.find(b"\n")
                if newline >= 0:
                    try:
                        event = json.loads(bytes(buffer[:newline]))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        self.fail("serve emitted a non-JSON ready line")
                    self.assertEqual(event.get("event"), "ready")
                    self.assertTrue(event.get("url"))
                    return event["url"].rstrip("/")
            self.fail("serve ready event not received within 70 seconds")
        finally:
            selector.close()

    def launch(self, profile):
        profile_root = self.root / profile["name"]
        home = profile_root / "home"
        tmp = profile_root / "tmp"
        project = profile_root / "ROOT"
        db = profile_root / "sessions.sqlite"
        config_dir = profile_root / "config-dir"
        for path in (home, tmp, project, config_dir):
            path.mkdir(parents=True, exist_ok=True)
        config = {}
        if profile["plugins"] is not None:
            config["plugins"] = profile["plugins"]
        if profile["custom"]:
            config["commands"] = {"goal": CUSTOM_GOAL}
        (project / "opencode.json").write_text(json.dumps(config), encoding="utf-8")
        token = uuid.uuid4().hex
        self.assertGreaterEqual(len(token), 32)
        self.assertLessEqual(len(token), 128)
        binary = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        host = os.environ.get("OPENCODE_BRIDGE_HOST")
        for name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun), ("OPENCODE_BRIDGE_HOST", host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        provider_url = "http://127.0.0.1:" + str(self.provider.server_address[1]) + "/v1"
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "TMPDIR": str(tmp),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        process = subprocess.Popen(
            [binary, "serve", "--db", str(db), "--directory", str(project), "--base-url", provider_url,
             "--model", "fixture-default", "--bun", bun, "--host", host, "--port", "0",
             "--step-accounting", "logical", "--model-route", "openai-chat", "--instructions", "v2",
             "--instruction-config", str(config_dir), "--tool-policy", "read", "--max-steps", "1",
             "--timeout-ms", "15000", "--tui-compat", "on"],
            cwd=project, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        self.processes.append(process)
        url = self.ready_url(process)
        return {"process": process, "url": url, "token": token, "project": project,
                "registration_deadline": time.monotonic() + 10}

    def session_create(self, server, session_id):
        status, response = self.api(server["url"], server["token"], "/api/session", {
            "id": session_id, "title": "goal discovery", "location": {"directory": str(server["project"])},
        })
        self.assertEqual(status, 200)
        self.assertEqual(response["data"]["id"], session_id)

    def goal_commands(self, server, deadline=None):
        status, response = self.api(server["url"], server["token"], "/api/command", deadline=deadline)
        self.assertEqual(status, 200)
        self.assertEqual(response["location"]["directory"], str(server["project"]))
        self.assertIsInstance(response["data"], list)
        return [item for item in response["data"] if item.get("name") == "goal"]

    def rpc(self, server, method, body, deadline=None):
        return self.api(server["url"], server["token"], "/api/rpc/opencode.goal/" + method, body, deadline=deadline)

    def assert_rpc_shape(self, response):
        self.assertEqual(response["_tag"], "RpcError")
        self.assertEqual(response["type"], "rpc.invalid_input")
        self.assertIsInstance(response.get("message"), str)
        self.assertTrue(response["message"])

    def check_rpc_contract(self, server, session_id, enabled, deadline):
        status, value = self.rpc(server, "get", {"input": {"sessionID": session_id}}, deadline)
        if enabled:
            self.assertEqual(status, 200)
            self.assertEqual(value, {"output": None})
            self.assertEqual(self.rpc(server, "get", {"input": {"sessionID": session_id}}, deadline),
                             (200, {"output": None}))
            for body in ({}, {"input": {}}):
                status, error = self.rpc(server, "get", body, deadline)
                self.assertEqual(status, 400)
                self.assert_rpc_shape(error)
            status, error = self.rpc(server, "missing", {"input": {}}, deadline)
            self.assertEqual(status, 400)
            self.assertEqual(error, {
                "_tag": "RpcError", "type": "rpc.method_not_found",
                "message": "Unknown RPC method: opencode.goal.missing",
            })
            return

        unavailable = {
            "_tag": "RpcError", "type": "rpc.unavailable",
            "message": "RPC is unavailable: opencode.goal",
        }
        self.assertEqual((status, value), (400, unavailable))
        for method, body in (("get", {"input": {"sessionID": session_id}}),
                             ("get", {"input": {"sessionID": session_id}}),
                             ("get", {}), ("get", {"input": {}}), ("missing", {"input": {}})):
            self.assertEqual(self.rpc(server, method, body, deadline), (400, unavailable))

    def wait_registration(self, server, profile, session_id):
        deadline = server["registration_deadline"]
        if not profile["rpc"]:
            unavailable = {
                "_tag": "RpcError", "type": "rpc.unavailable",
                "message": "RPC is unavailable: opencode.goal",
            }
            final_window_start = deadline - 1.1
            final_window_end = deadline - 1.0
            while True:
                now = time.monotonic()
                self.assertLess(now, deadline, "negative registration poll exceeded its deadline")
                final_pair = now >= final_window_start
                if final_pair:
                    self.assertLessEqual(now, final_window_end,
                                         "final negative registration pair missed its start window")
                else:
                    if now >= final_window_start - 0.1:
                        time.sleep(min(0.1, max(0, final_window_start - time.monotonic())))
                        continue
                commands = self.goal_commands(server, deadline)
                catalog_matches = (
                    len(commands) == 0 if profile["description"] is None
                    else len(commands) == 1 and commands[0].get("description") == profile["description"]
                )
                self.assertTrue(catalog_matches,
                                "disabled goal command catalog changed during negative polling")
                self.assertLessEqual(time.monotonic(), deadline,
                                     "negative catalog response arrived after deadline")
                rpc = self.rpc(server, "get", {"input": {"sessionID": session_id}}, deadline)
                self.assertEqual(rpc, (400, unavailable),
                                 "disabled goal RPC unexpectedly became available")
                self.assertLessEqual(time.monotonic(), deadline,
                                     "negative RPC response arrived after deadline")
                if final_pair:
                    return
                time.sleep(min(0.1, max(0, final_window_start - time.monotonic())))

        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            commands = self.goal_commands(server, deadline)
            if deadline - time.monotonic() <= 0:
                break
            rpc = self.rpc(server, "get", {"input": {"sessionID": session_id}}, deadline)
            catalog_matches = (
                len(commands) == 0 if profile["description"] is None
                else len(commands) == 1 and commands[0].get("description") == profile["description"]
            )
            if profile["rpc"]:
                if catalog_matches and rpc == (200, {"output": None}):
                    self.check_rpc_contract(server, session_id, True, deadline)
                    return
            time.sleep(min(0.1, max(0, deadline - time.monotonic())))
        self.fail("goal command or RPC did not register within 10 seconds")

    def descendants(self, root_pid):
        parents = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
                parents[int(entry.name)] = int(fields[1])
            except (OSError, ValueError, IndexError):
                continue
        result = set()
        frontier = {root_pid}
        while frontier:
            children = {pid for pid, parent in parents.items() if parent in frontier and pid not in result}
            result.update(children)
            frontier = children
        return result

    def assert_children_gone(self, child_pids, deadline):
        while time.monotonic() < deadline:
            active = set()
            for pid in child_pids:
                try:
                    state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
                    if state != "Z":
                        active.add(pid)
                except FileNotFoundError:
                    pass
                except (OSError, ValueError, IndexError):
                    try:
                        os.kill(pid, 0)
                        active.add(pid)
                    except ProcessLookupError:
                        pass
                    except PermissionError:
                        active.add(pid)
            if not active:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("server child process remained after close")

    def close_server(self, server):
        self.assertIsNone(server["process"].poll(), "server exited before successful close")
        child_pids = self.descendants(server["process"].pid)
        deadline = time.monotonic() + 10
        result = self.command(server, {"id": "close", "op": "close"}, timeout=10)
        self.assertIsNone(result)
        self.assertEqual(server["process"].wait(timeout=max(0, deadline - time.monotonic())), 0)
        self.assert_children_gone(child_pids, deadline)

    def run_profile(self, profile, index):
        server = self.launch(profile)
        closed = False
        try:
            session_id = "goal-discovery-session-" + str(index)
            self.session_create(server, session_id)
            if not profile["rpc"]:
                self.check_rpc_contract(server, session_id, False, server["registration_deadline"])
            self.wait_registration(server, profile, session_id)
            if index == 0:
                with self.provider_state.lock:
                    self.assertEqual(self.provider_state.requests, [], "RPC reads unexpectedly called the model")
                    self.assertEqual(self.provider_state.errors, [])
                prompt = self.command(server, {
                    "id": "p", "op": "session.prompt", "sessionID": session_id,
                    "itemID": "goal-discovery-item", "text": "Reply GOAL_DISCOVERY_OK",
                })
                self.assertEqual(prompt["sessionID"], session_id)
                self.assertEqual(prompt["itemID"], "goal-discovery-item")
                idle = self.command(server, {"id": "idle", "op": "session.awaitIdle", "sessionID": session_id}, timeout=30)
                self.assertIsNone(idle)
                with self.provider_state.lock:
                    self.assertEqual(len(self.provider_state.requests), 1)
                    self.assertEqual(self.provider_state.errors, [])
            self.close_server(server)
            closed = True
        finally:
            if not closed and server["process"].poll() is None:
                try:
                    self.close_server(server)
                except Exception:
                    try:
                        os.killpg(server["process"].pid, signal.SIGTERM)
                        server["process"].wait(timeout=2)
                    except (ProcessLookupError, subprocess.TimeoutExpired):
                        try:
                            os.killpg(server["process"].pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        server["process"].wait(timeout=3)

    def test_goal_command_and_rpc_follow_plugin_configuration(self):
        for index, profile in enumerate(PROFILES):
            with self.subTest(profile=profile["name"]):
                self.run_profile(profile, index)
        with self.provider_state.lock:
            self.assertEqual(self.provider_state.errors, [])


if __name__ == "__main__":
    unittest.main()
