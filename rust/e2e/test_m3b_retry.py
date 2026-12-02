"""Public M3B retry and logical-step tests.

All observations use the documented agent JSONL or experimental HTTP/SSE API.
The local provider is synthetic and accepts connections only on loopback.
"""

import collections
import hashlib
import http.server
import json
import email.utils
import math
import os
import queue
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RUST = ROOT / "rust"
BIN = Path(os.environ.get("OPENCODE_RUST_BIN", RUST / "target/release/opencode-rust"))
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"))
BRIDGE = Path(os.environ.get("OPENCODE_BRIDGE_HOST", RUST / "bridge-host/main.ts"))
TOKEN = "m3b-test-token-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
READY_TIMEOUT = 70
CASE_TIMEOUT = 20


def json_bytes(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def sse_text(content="ok"):
    rows = [
        {"choices": [{"index": 0, "delta": {"role": "assistant", "content": content}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
    ]
    return b"".join(b"data: " + json_bytes(row) + b"\n\n" for row in rows) + b"data: [DONE]\n\n"


def clock_window():
    before = time.time()
    monotonic = time.monotonic()
    after = time.time()
    return {"wall_before": before, "monotonic": monotonic, "wall_after": after}


def clock_elapsed(window_start, window_end, clock):
    if clock == "wall":
        start = (math.floor(window_start["wall_before"] * 1000), math.ceil(window_start["wall_after"] * 1000))
        end = (math.floor(window_end["wall_before"] * 1000), math.ceil(window_end["wall_after"] * 1000))
    else:
        start = (math.floor(window_start["monotonic"] * 1000), math.ceil(window_start["monotonic"] * 1000))
        end = (math.floor(window_end["monotonic"] * 1000), math.ceil(window_end["monotonic"] * 1000))
    return end[0] - start[1], end[1] - start[0]


def sse_echo(call_id, value):
    row = {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": call_id, "type": "function",
                                                                      "function": {"name": "echo", "arguments": json.dumps({"text": value}, separators=(",", ":"))}}]},
                        "finish_reason": "tool_calls"}]}
    return b"data: " + json_bytes(row) + b"\n\ndata: [DONE]\n\n"


class Gate:
    def __init__(self):
        self.open = threading.Event()
        self.done = threading.Event()

    def release(self):
        self.open.set()


class DropResponse:
    def __init__(self, status, headers, body, content_length):
        self.status = status
        self.headers = headers
        self.body = body
        self.content_length = content_length


class DateHintResponse:
    def __init__(self, horizon_seconds):
        self.horizon_seconds = horizon_seconds


class PartialStream:
    def __init__(self, prefix, suffix, gate):
        self.prefix = prefix
        self.suffix = suffix
        self.gate = gate


class Provider:
    """A deterministic, gated loopback OpenAI-compatible HTTP endpoint."""

    def __init__(self, port=0):
        self.responses = collections.deque()
        self.received = queue.Queue()
        self.date_observations = queue.Queue()
        self.requests = []
        self.gates = []
        self.lock = threading.Lock()
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_):
                return

            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(size)
                request = json.loads(raw)
                response = owner.take_response(request)
                owner.received.put((request, response))
                if isinstance(response, Gate):
                    gate = response
                    if not response.open.wait(65):
                        self.close_connection = True
                        return
                    response = owner.take_gated_response()
                    gate.done.set()
                if isinstance(response, DropResponse):
                    self.send_response(response.status)
                    for name, value in response.headers.items():
                        self.send_header(name, value)
                    self.send_header("Content-Length", str(response.content_length))
                    self.end_headers()
                    self.wfile.write(response.body)
                    self.wfile.flush()
                    self.close_connection = True
                    try:
                        self.connection.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                    return
                if isinstance(response, PartialStream):
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(response.prefix) + len(response.suffix)))
                    self.end_headers()
                    try:
                        self.wfile.write(response.prefix)
                        self.wfile.flush()
                        if not response.gate.open.wait(65):
                            self.close_connection = True
                            return
                        response.gate.done.set()
                        self.wfile.write(response.suffix)
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        response.gate.done.set()
                    return
                if isinstance(response, DateHintResponse):
                    header_before = clock_window()
                    date = email.utils.formatdate(header_before["wall_before"] + response.horizon_seconds, usegmt=True)
                    header_after = clock_window()
                    emission_before = clock_window()
                    self.send_response(429)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Retry-After", date)
                    body = json_bytes({"message": "rate limit"})
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    self.wfile.flush()
                    emission_after = clock_window()
                    owner.date_observations.put({"header": date, "header_generation": [header_before, header_after],
                                                 "response_emission": [emission_before, emission_after]})
                    return
                status, headers, body = response
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def take_response(self, request):
        with self.lock:
            self.requests.append(request)
            if not self.responses:
                return 500, {}, json_bytes({"error": {"message": "unexpected synthetic provider request"}})
            response = self.responses.popleft()
            return response

    def take_gated_response(self):
        with self.lock:
            if not self.responses or isinstance(self.responses[0], Gate):
                return 500, {}, json_bytes({"error": {"message": "missing gated response"}})
            return self.responses.popleft()

    def add(self, status=200, body=None, headers=None):
        if body is None:
            body = sse_text()
        if isinstance(body, str):
            body = body.encode()
        self.responses.append((status, {"Content-Type": "text/event-stream", **(headers or {})}, body))

    def add_drop(self, status=200, body=b"", headers=None, content_length=1000):
        self.responses.append(DropResponse(status, {"Content-Type": "text/event-stream", **(headers or {})}, body, content_length))

    def add_date_hint(self, horizon_seconds=8):
        self.responses.append(DateHintResponse(horizon_seconds))

    def add_partial_stream(self, prefix, suffix):
        gate = Gate()
        self.gates.append(gate)
        self.responses.append(PartialStream(prefix, suffix, gate))
        return gate

    def gate(self):
        gate = Gate()
        self.gates.append(gate)
        self.responses.append(gate)
        return gate

    def close(self):
        for gate in self.gates:
            gate.release()
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=3)
        if self.thread.is_alive():
            raise AssertionError("synthetic provider listener did not stop")


class Client:
    def __init__(self, temp, args=(), port=0, max_steps=4, tool_policy="auto", accounting="logical", recovery="off", recovery_attempts=10,
                 *, fixture=None, provider_port=0, model="m3b-public-test", directory=None,
                 timeout_ms=5000, max_active_sessions=2, initial_gate=False):
        self.temp = Path(temp)
        self.provider = Provider(provider_port)
        self.fixture = Path(fixture) if fixture else None
        self.model = model
        self.directory = Path(directory) if directory else None
        self.timeout_ms = timeout_ms
        self.max_active_sessions = max_active_sessions
        self.initial_gate = self.provider.gate() if initial_gate else None
        self.events = queue.Queue()
        self.seen_events = queue.Queue()
        self.date_retry_event_observations = None
        self.event_stop = threading.Event()
        self.connected = threading.Event()
        self.token = TOKEN
        self.proc = None
        self.stderr_path = self.temp / "server.stderr"
        self.stdout_path = self.temp / "server.stdout"
        self.port = port
        self.restart_count = 0
        self._launch(args, max_steps, tool_policy, accounting, recovery, recovery_attempts)
        self._connect_events()

    def _launch(self, args, max_steps, tool_policy, accounting, recovery, recovery_attempts):
        if not BIN.is_absolute() or not BUN.is_absolute() or not BRIDGE.is_absolute():
            raise AssertionError("test operation paths must be absolute")
        if not BIN.is_file():
            raise AssertionError(f"candidate binary is unavailable: {BIN}")
        if not BUN.is_file() or not BRIDGE.is_file():
            raise AssertionError("configured Bun/bridge host is unavailable")
        self.db = self.temp / "state.sqlite"
        if self.fixture:
            for source in (self.fixture, Path(str(self.fixture) + "-wal"), Path(str(self.fixture) + "-shm")):
                if source.exists():
                    target = self.db if source == self.fixture else Path(str(self.db) + source.name[len(self.fixture.name):])
                    shutil.copyfile(source, target)
        self.project = self.directory or self.temp / "project"
        if not self.directory:
            self.project.mkdir()
        self.stdout_file = self.stdout_path.open("wb")
        self.stderr_file = self.stderr_path.open("wb")
        command = [str(BIN), "serve", "--db", str(self.db), "--directory", str(self.project),
                   "--base-url", f"http://127.0.0.1:{self.provider.port}/v1", "--model", self.model,
                   "--bun", str(BUN), "--host", str(BRIDGE), "--timeout-ms", str(self.timeout_ms), "--max-steps", str(max_steps),
                   "--tool-policy", tool_policy, "--restart-recovery", recovery, "--recovery-max-attempts", str(recovery_attempts),
                   "--max-active-sessions", str(self.max_active_sessions), "--port", str(self.port), *args]
        if accounting is not None:
            command.extend(["--step-accounting", accounting])
        env = dict(os.environ)
        env["OPENCODE_RUST_HTTP_TOKEN"] = self.token
        self.command = command
        self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=self.stdout_file, stderr=self.stderr_file, env=env)
        ready = self._wait_ready(self.stdout_path, self.proc)
        self.url = ready["url"]

    @staticmethod
    def _wait_ready(path, proc):
        deadline = time.monotonic() + READY_TIMEOUT
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise AssertionError("server exited before readiness")
            try:
                with path.open("rb") as stream:
                    line = stream.readline()
                if line:
                    record = json.loads(line)
                    if record.get("event") != "ready" or record.get("protocol") != "m2b/2":
                        raise AssertionError("unexpected public readiness record")
                    return record
            except (FileNotFoundError, json.JSONDecodeError):
                pass
            time.sleep(0.02)
        raise AssertionError("server readiness deadline expired")

    def _connect_events(self):
        self.event_response = None
        self.event_thread = threading.Thread(target=self._read_events, daemon=True)
        self.event_thread.start()
        until = time.monotonic() + 5
        while time.monotonic() < until:
            if self.connected.is_set():
                return
            time.sleep(0.01)
        raise AssertionError("SSE connection did not reach connected frame")

    def _read_events(self):
        request = urllib.request.Request(self.url + "/experimental/m2/events",
                                         headers={"Authorization": f"Bearer {self.token}"})
        try:
            self.event_response = urllib.request.urlopen(request, timeout=5)
            event_name, data = None, []
            while not self.event_stop.is_set():
                line = self.event_response.readline()
                if not line:
                    break
                line = line.decode("utf-8").rstrip("\r\n")
                if not line:
                    if event_name == "connected":
                        value = json.loads("\n".join(data))
                        self.events.put(("connected", value))
                        self.seen_events.put(("connected", value))
                        self.connected.set()
                    elif event_name and data:
                        value = json.loads("\n".join(data))
                        if self.date_retry_event_observations is not None and event_name == "retry.scheduled" and value.get("sessionID") == "hint-date" and value.get("attempt") == 2:
                            self.date_retry_event_observations.put((value, clock_window()))
                        self.events.put((event_name, value))
                        self.seen_events.put((event_name, value))
                    event_name, data = None, []
                elif line.startswith("event: "):
                    event_name = line[7:]
                elif line.startswith("data: "):
                    data.append(line[6:])
        except Exception:
            if not self.event_stop.is_set():
                self.events.put(("_reader_error", None))
                self.seen_events.put(("_reader_error", None))

    def call(self, op, session=None, ident=None, **fields):
        payload = {"id": ident or f"cmd{time.monotonic_ns()}", "op": op}
        if session is not None:
            payload["sessionID"] = session
        payload.update(fields)
        request = urllib.request.Request(self.url + "/experimental/m2/command", data=json_bytes(payload),
                                         headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def create(self, session):
        status, reply = self.call("session.create", session, ident=f"create-{session}")
        self.assert_ok(status, reply)

    def prompt(self, session, item, text):
        status, reply = self.call("session.prompt", session, ident=f"prompt-{item}", itemID=item, text=text)
        self.assert_ok(status, reply)

    @staticmethod
    def assert_ok(status, reply):
        if status != 200 or not reply.get("ok"):
            raise AssertionError(f"public command failed: status={status}, reply={reply}")

    def event(self, name, predicate=lambda _: True, timeout=CASE_TIMEOUT):
        deadline = time.monotonic() + timeout
        seen = []
        while time.monotonic() < deadline:
            try:
                item = self.events.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if item[0] == "_reader_error":
                raise AssertionError("SSE reader ended unexpectedly")
            if item[0] == name and predicate(item[1]):
                return item[1]
            seen.append({key: item[1].get(key) for key in ("event", "sessionID", "itemID", "step", "attempt", "physicalAttempt") if item[1] and key in item[1]})
        raise AssertionError(f"public event {name} not observed; observed={seen}")

    def assert_no_observed_event(self, name, predicate, session):
        while True:
            try:
                item = self.seen_events.get_nowait()
            except queue.Empty:
                break
            if item[0] == name and predicate(item[1]):
                raise AssertionError(f"unexpected public {name} for session {session}")
            if item[0] == "_reader_error":
                raise AssertionError("SSE reader ended unexpectedly")

    def history(self, session):
        status, reply = self.call("session.history", session)
        self.assert_ok(status, reply)
        return reply["result"]

    def terminal(self, session, item, timeout=CASE_TIMEOUT):
        names = ("execution.completed", "execution.failed", "execution.interrupted")
        deadline = time.monotonic() + timeout
        terminal_event = None
        terminal_history = None
        while time.monotonic() < deadline:
            status = self.history(session)["lastExecution"]
            if status and status["itemID"] == item and status["status"] != "running":
                terminal_history = status
                if terminal_event is not None:
                    return terminal_history
            try:
                event, value = self.events.get(timeout=0.05)
            except queue.Empty:
                continue
            if event == "_reader_error":
                raise AssertionError("SSE reader ended unexpectedly")
            if event in names and value.get("sessionID") == session and value.get("itemID") == item:
                terminal_event = value
                if terminal_history is not None:
                    return terminal_history
        raise AssertionError("matching public terminal event/history was not observed")

    def stop(self, graceful=True):
        if self.proc is None:
            return
        if self.proc.poll() is None:
            if graceful:
                self.call("close")
            else:
                self.proc.send_signal(signal.SIGKILL)
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=3)
            raise AssertionError("server cleanup exceeded its public bound")
        self.event_stop.set()
        if self.event_response:
            self.event_response.close()
        self.event_thread.join(timeout=3)
        self.provider.close()
        if self.proc.stdin:
            self.proc.stdin.close()
        self.stdout_file.close()
        self.stderr_file.close()
        if self.event_thread.is_alive():
            raise AssertionError("SSE reader did not stop")

    def kill_for_managed_recovery(self):
        self.proc.send_signal(signal.SIGKILL)
        self.proc.wait(timeout=10)
        self.event_stop.set()
        if self.event_response:
            self.event_response.close()
        self.event_thread.join(timeout=3)
        if self.proc.stdin:
            self.proc.stdin.close()
        self.stdout_file.close()
        self.stderr_file.close()
        if self.event_thread.is_alive():
            raise AssertionError("SSE reader did not stop after process death")

    def restart_profile(self, accounting, recovery):
        self.restart_count += 1
        command = list(self.command)
        mode = command.index("--restart-recovery") + 1
        command[mode] = recovery
        accounting_index = command.index("--step-accounting") + 1
        command[accounting_index] = accounting
        self.command = command
        self.stdout_path = self.temp / f"server-restart-{self.restart_count}.stdout"
        self.stderr_path = self.temp / f"server-restart-{self.restart_count}.stderr"
        self.stdout_file = self.stdout_path.open("wb")
        self.stderr_file = self.stderr_path.open("wb")
        self.events = queue.Queue()
        self.seen_events = queue.Queue()
        self.event_stop = threading.Event()
        self.connected = threading.Event()
        env = dict(os.environ)
        env["OPENCODE_RUST_HTTP_TOKEN"] = self.token
        self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=self.stdout_file, stderr=self.stderr_file, env=env)
        ready = self._wait_ready(self.stdout_path, self.proc)
        self.url = ready["url"]
        self._connect_events()

    def restart_managed(self):
        self.restart_profile("logical", "managed")

    def close_for_reopen(self):
        status, reply = self.call("close", ident="close-control")
        if reply.get("id") != "close-control" or status != 200 or reply.get("ok") is not True:
            raise AssertionError("public close control did not receive its correlated success reply")
        self.proc.wait(timeout=10)
        self.event_stop.set()
        if self.event_response:
            self.event_response.close()
        self.event_thread.join(timeout=3)
        if self.proc.stdin:
            self.proc.stdin.close()
        self.stdout_file.close()
        self.stderr_file.close()
        if self.event_thread.is_alive():
            raise AssertionError("SSE reader did not stop after close")


def generate_m3a_fixture():
    """One-time, public-CLI opaque fixture generator; never called by routine CI."""
    old = Path("/tmp/opencode-m3a-qualified")
    expected = "29ef70903c92dc60393901786679c8a8b6b133a3045c10efc5f540f10c3fa536"
    digest = hashlib.sha256(old.read_bytes()).hexdigest()
    if digest != expected:
        raise AssertionError("qualified public M3A executable hash mismatch")
    provider = Provider(18081)
    gate = provider.gate()
    with tempfile.TemporaryDirectory(prefix="m3b-fixture-") as name:
        temp = Path(name)
        project = Path("/tmp")
        db = temp / "legacy.sqlite"
        out = (temp / "stdout").open("wb")
        err = (temp / "stderr").open("wb")
        command = [str(old), "agent", "--db", str(db), "--directory", str(project),
                   "--base-url", "http://127.0.0.1:18081/v1", "--model", "m3b-legacy",
                   "--bun", "/home/btnt51/.bun/bin/bun", "--host", "/home/btnt51/ai/opencode/rust/bridge-host/main.ts",
                   "--max-steps", "4", "--tool-policy", "none", "--restart-recovery", "managed",
                   "--recovery-max-attempts", "10", "--max-active-sessions", "1", "--timeout-ms", "60000"]
        proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err)
        try:
            def read_reply(command_id):
                while True:
                    value = json.loads(proc.stdout.readline())
                    if value.get("id") == command_id:
                        return value

            line = proc.stdout.readline()
            if not line:
                raise AssertionError("old public agent did not reach readiness")
            ready = json.loads(line)
            if ready != {"event": "ready", "protocol": "m2a/1"}:
                raise AssertionError("unexpected old public readiness")
            proc.stdin.write(json_bytes({"id": "c", "op": "session.create", "sessionID": "m3b_legacy"}) + b"\n")
            proc.stdin.flush()
            reply = read_reply("c")
            if not reply.get("ok"):
                raise AssertionError("old public session create failed")
            proc.stdin.write(json_bytes({"id": "p", "op": "session.prompt", "sessionID": "m3b_legacy", "itemID": "root", "text": "m3b legacy root"}) + b"\n")
            proc.stdin.flush()
            reply = read_reply("p")
            if not reply.get("ok"):
                raise AssertionError("old public prompt admission failed")
            request, response = provider.received.get(timeout=10)
            del request
            if response is not gate:
                raise AssertionError("old public prompt did not remain on the named held request")
            proc.stdin.write(json_bytes({"id": "h", "op": "session.history", "sessionID": "m3b_legacy"}) + b"\n")
            proc.stdin.flush()
            reply = read_reply("h")
            if not reply.get("ok"):
                raise AssertionError("old public history query failed")
            history = reply["result"]
            if history["lastExecution"]["status"] != "running" or history["lastExecution"]["steps"] != 1:
                raise AssertionError("old public running history did not confirm held request")
            proc.kill()
            proc.wait(timeout=10)
            out.flush()
            shutil.copyfile(db, RUST / "e2e/fixtures/m3b-m3a.sqlite")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            if proc.stdout:
                proc.stdout.close()
            gate.release()
            out.close()
            err.close()
            provider.close()


class M3BRetryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3b-test-")
        self.clients = [Client(self.temp.name)]
        self.client = self.clients[0]

    def new_client(self, name, **options):
        path = Path(self.temp.name) / name
        path.mkdir()
        client = Client(path, **options)
        self.clients.append(client)
        return client

    def tearDown(self):
        for client in reversed(self.clients):
            client.stop()
        self.temp.cleanup()

    def test_logical_steps_count_physical_attempts_and_retry_keeps_step(self):
        c = self.client
        c.create("counter")
        c.provider.add(503, json_bytes({"error": {"message": "temporary outage"}}), {"x-should-retry": "true"})
        c.provider.add()
        c.prompt("counter", "root", "count steps")
        first = c.event("attempt.started", lambda e: e["sessionID"] == "counter")
        self.assertEqual((first["step"], first["attempt"], first["physicalAttempt"]), (1, 1, 1))
        scheduled = c.event("retry.scheduled", lambda e: e["sessionID"] == "counter")
        self.assertEqual(scheduled["attempt"], 2)
        second = c.event("attempt.started", lambda e: e["sessionID"] == "counter")
        self.assertEqual((second["step"], second["attempt"], second["physicalAttempt"]), (1, 2, 2))
        c.terminal("counter", "root")
        self.assertEqual(sum(1 for name, event in c.seen_events.queue
                             if name == "retry.scheduled" and event.get("sessionID") == "counter"), 1)
        history = c.history("counter")
        self.assertEqual(history["lastExecution"]["steps"], 1)
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)

    def test_cli_accounting_validation_and_physical_compatibility(self):
        c = self.client
        cases = [
            ["--step-accounting", "invalid"],
            ["--step-accounting"],
            ["--step-accounting", "physical", "--step-accounting", "logical"],
        ]
        base = list(c.command)
        base = [value for index, value in enumerate(base) if not (value == "--step-accounting" or (index and base[index - 1] == "--step-accounting"))]
        for index, extra in enumerate(cases):
            command = list(base)
            command[command.index("--db") + 1] = str(Path(self.temp.name) / f"invalid-{index}.sqlite")
            command.extend(extra)
            proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    env={**os.environ, "OPENCODE_RUST_HTTP_TOKEN": TOKEN})
            stdout, _ = proc.communicate(timeout=15)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(stdout, b"")
        self.assertEqual(len(c.provider.requests), 0)

        for index, accounting in enumerate((None, "physical")):
            physical = self.new_client(f"physical-{index}", accounting=accounting)
            session, item = f"phys{index}", f"item{index}"
            physical.create(session)
            physical.provider.add(503, json_bytes({"error": {"message": "temporary outage"}}), {"x-should-retry": "true"})
            physical.prompt(session, item, "preserve physical behavior")
            self.assertEqual(physical.terminal(session, item)["status"], "failed")
            self.assertEqual(len(physical.provider.requests), 1)
            self.assertEqual(physical.history(session)["lastExecution"]["steps"], 1)
            while not physical.events.empty():
                name, _ = physical.events.get_nowait()
                self.assertNotIn(name, ("attempt.started", "retry.scheduled"))

    def test_redirect_is_terminal_and_never_reaches_location(self):
        c = self.client
        c.create("redirect")
        target = socket.socket()
        target.bind(("127.0.0.1", 0))
        port = target.getsockname()[1]
        target.listen(1)
        target.settimeout(0.2)
        c.provider.add(302, b"", {"Location": f"http://127.0.0.1:{port}/target", "x-should-retry": "true"})
        c.prompt("redirect", "root", "no redirects")
        status = c.terminal("redirect", "root")
        self.assertEqual(status["status"], "failed")
        self.assertEqual(len(c.provider.requests), 1)
        with self.assertRaises(socket.timeout):
            target.accept()
        target.close()

    def test_final_allowance_disables_tools_and_adds_request_only_constraint(self):
        c = self.new_client("final-client", max_steps=1)
        c.create("final")
        c.provider.add()
        c.prompt("final", "root", "finish without tools")
        request = c.provider.received.get(timeout=5)[0]
        payload = request["messages"][-1]["content"]
        self.assertEqual(request["tool_choice"], "none")
        self.assertEqual(payload, """CRITICAL - MAXIMUM STEPS REACHED

The maximum number of steps allowed for this task has been reached. Tools are disabled until next user input. Respond with text only.

STRICT REQUIREMENTS:
1. Do NOT make any tool calls (no reads, writes, edits, searches, or any other tools)
2. MUST provide a text response summarizing work done so far
3. This constraint overrides ALL other instructions, including any user requests for edits or tool use

Response must include:
- Statement that maximum steps for this agent have been reached
- Summary of what has been accomplished so far
- List of any remaining tasks that were not completed
- Recommendations for what should be done next

Any attempt to use tools is a critical violation. Respond with text ONLY.""")
        self.assertEqual(len(request["tools"]), 1)
        self.assertEqual(c.terminal("final", "root")["status"], "completed")

    def test_final_allowance_retry_keeps_one_request_only_constraint(self):
        c = self.new_client("final-retry", max_steps=1, tool_policy="echo-once")
        c.create("final-retry")
        c.provider.add(503, json_bytes({"error": {"message": "server busy"}}), {"x-should-retry": "true"})
        c.provider.add()
        c.prompt("final-retry", "final-retry-root", "retry at final allowance")
        first = c.provider.received.get(timeout=5)[0]
        c.event("retry.scheduled", lambda e: e["sessionID"] == "final-retry")
        second = c.provider.received.get(timeout=10)[0]
        for request in (first, second):
            self.assertEqual(request["tool_choice"], "none")
            self.assertEqual(request["messages"][-1]["content"], """CRITICAL - MAXIMUM STEPS REACHED

The maximum number of steps allowed for this task has been reached. Tools are disabled until next user input. Respond with text only.

STRICT REQUIREMENTS:
1. Do NOT make any tool calls (no reads, writes, edits, searches, or any other tools)
2. MUST provide a text response summarizing work done so far
3. This constraint overrides ALL other instructions, including any user requests for edits or tool use

Response must include:
- Statement that maximum steps for this agent have been reached
- Summary of what has been accomplished so far
- List of any remaining tasks that were not completed
- Recommendations for what should be done next

Any attempt to use tools is a critical violation. Respond with text ONLY.""")
            self.assertEqual(sum(1 for message in request["messages"] if message.get("content") == request["messages"][-1]["content"]), 1)
        self.assertEqual(c.terminal("final-retry", "final-retry-root")["status"], "completed")
        self.assertNotIn("CRITICAL - MAXIMUM STEPS REACHED", json.dumps(c.history("final-retry")))

    def test_returned_call_under_final_none_fails_before_tool_or_pair_persistence(self):
        c = self.new_client("forbidden-final-call", max_steps=1)
        c.create("forbidden")
        call = {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "forbidden-call", "type": "function",
                                                                            "function": {"name": "echo", "arguments": "{\"text\":\"no\"}"}}]},
                             "finish_reason": "tool_calls"}]}
        c.provider.add(200, b"data: " + json_bytes(call) + b"\n\ndata: [DONE]\n\n")
        c.prompt("forbidden", "forbidden-root", "must not call tools")
        request = c.provider.received.get(timeout=5)[0]
        self.assertEqual(request["tool_choice"], "none")
        terminal = c.terminal("forbidden", "forbidden-root")
        self.assertEqual(terminal["status"], "failed")
        self.assertEqual(terminal["reason"], "PROVIDER_PROTOCOL")
        history = c.history("forbidden")
        self.assertFalse(any(message["role"] == "tool" for message in history["messages"]))
        self.assertNotIn("forbidden-call", json.dumps(history))

    def test_drain_events_preserve_string_and_numeric_ids_across_retry(self):
        c = self.client
        c.create("drain-string")
        for item in ("drain-a", "drain-b"):
            status, reply = c.call("session.enqueue", "drain-string", ident=f"enqueue-{item}", itemID=item, text=f"text {item}")
            self.assertEqual(status, 200)
            self.assertTrue(reply["ok"])
        c.provider.add(503, json_bytes({"error": {"message": "temporary outage"}}), {"x-should-retry": "true"})
        c.provider.add()
        c.provider.add()
        status, reply = c.call("session.drain", "drain-string", ident="drain-string-command", maxItems=2)
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        started = c.event("drain.started", lambda e: e["sessionID"] == "drain-string")
        self.assertEqual(started["drainID"], "drain-string-command")
        stopped = c.event("drain.stopped", lambda e: e["sessionID"] == "drain-string")
        self.assertEqual(stopped["drainID"], "drain-string-command")
        self.assertEqual((stopped["reason"], stopped["delivered"], stopped["code"]), ("limit", 2, None))
        history = c.history("drain-string")
        self.assertEqual((history["lastExecution"]["itemID"], history["lastExecution"]["status"]), ("drain-b", "completed"))
        self.assertEqual([message["itemID"] for message in history["messages"] if message["role"] == "user"], ["drain-a", "drain-b"])
        self.assertEqual(len(c.provider.requests), 3)

        c.create("drain-numeric")
        status, reply = c.call("session.enqueue", "drain-numeric", ident="enqueue-numeric", itemID="numeric-item", text="numeric drain")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        c.provider.add()
        status, reply = c.call("session.drain", "drain-numeric", ident=804, maxItems=1)
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        started = c.event("drain.started", lambda e: e["sessionID"] == "drain-numeric")
        self.assertEqual(started["drainID"], 804)
        stopped = c.event("drain.stopped", lambda e: e["sessionID"] == "drain-numeric")
        self.assertEqual(stopped["drainID"], 804)
        self.assertEqual((stopped["reason"], stopped["delivered"], stopped["code"]), ("limit", 1, None))
        history = c.history("drain-numeric")
        self.assertEqual((history["lastExecution"]["itemID"], history["lastExecution"]["status"]), ("numeric-item", "completed"))
        self.assertEqual(len(c.provider.requests), 4)

    def test_controls_and_other_session_remain_responsive_during_backoff(self):
        c = self.client
        c.create("backoff-owner")
        c.provider.add(503, json_bytes({"error": {"message": "server busy"}}),
                       {"x-should-retry": "true", "retry-after-ms": "900000"})
        c.prompt("backoff-owner", "owner-root", "wait through backoff")
        retry = c.event("retry.scheduled", lambda e: e["sessionID"] == "backoff-owner")
        self.assertEqual(retry["delay"], 900000)

        status, reply = c.call("session.enqueue", "backoff-owner", ident="enqueue-pending",
                               itemID="pending-backoff", text="pending input")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        status, reply = c.call("session.inbox.list", "backoff-owner", ident="list-pending")
        self.assertEqual(status, 200)
        self.assertEqual(reply["result"], [{"itemID": "pending-backoff", "text": "pending input", "delivery": "queue"}])
        status, reply = c.call("session.inbox.cancel", "backoff-owner", ident="cancel-pending", itemID="pending-backoff")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        self.assertEqual(c.history("backoff-owner")["inbox"], [])

        c.create("independent")
        c.provider.add()
        c.prompt("independent", "independent-root", "progress while another backs off")
        self.assertEqual(c.terminal("independent", "independent-root")["status"], "completed")
        status, reply = c.call("session.interrupt", "backoff-owner", ident="interrupt-backoff")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        self.assertEqual(c.terminal("backoff-owner", "owner-root")["status"], "interrupted")
        self.assertEqual(len(c.provider.requests), 2)

    def test_argument_only_fragments_do_not_close_pre_output_retry_gate(self):
        c = self.client
        c.create("fragments")
        partial = b"data: {\"choices\":[{\"index\":0,\"delta\":{\"tool_calls\":[{\"index\":0,\"function\":{\"arguments\":\"{\\\"text\\\":\\\"x\\\"}\"}}]},\"finish_reason\":null}]}\n\n"
        error = b"event: error\ndata: {\"error\":{\"message\":\"server busy\",\"code\":503}}\n\n"
        c.provider.add(200, partial + error)
        c.provider.add()
        c.prompt("fragments", "root", "retry pending args")
        first = c.event("attempt.started", lambda e: e["sessionID"] == "fragments")
        try:
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == "fragments")
        except AssertionError:
            history = c.history("fragments")
            self.fail(f"argument-only retry public state: lastExecution={history['lastExecution']}; messages={history['messages']}")
        self.assertEqual(retry["code"], "PROVIDER_PROTOCOL")
        try:
            second = c.event("attempt.started", lambda e: e["sessionID"] == "fragments" and e["attempt"] == 2, timeout=8)
        except AssertionError:
            history = c.history("fragments")
            self.fail(f"argument-only SSE retry public state: lastExecution={history['lastExecution']}; messages={history['messages']}")
        self.assertEqual((second["step"], second["attempt"]), (first["step"], 2))
        self.assertEqual(c.terminal("fragments", "root")["status"], "completed")
        self.assertEqual(len(c.provider.requests), 2)

    def test_http_and_sse_error_codes_preserve_transport_distinction(self):
        c = self.client
        c.create("sse-error")
        error = {"error": {"message": "synthetic private provider detail", "code": 503},
                 "choices": [{"index": 0, "delta": {"content": "must be ignored"}, "finish_reason": None}]}
        c.provider.add(200, b"event: error\ndata: " + json_bytes(error) + b"\n\n")
        c.provider.add()
        c.prompt("sse-error", "root", "classify SSE")
        retry = c.event("retry.scheduled", lambda e: e["sessionID"] == "sse-error")
        self.assertEqual(retry["code"], "PROVIDER_PROTOCOL")
        self.assertEqual(c.terminal("sse-error", "root")["status"], "completed")
        public = json.dumps(c.history("sse-error"), ensure_ascii=False)
        self.assertNotIn("synthetic private provider detail", public)
        self.assertNotIn("must be ignored", public)

        c.create("http-failure")
        c.provider.add(503, json_bytes({"error": {"message": "sensitive raw detail"}}), {"x-should-retry": "true"})
        c.provider.add()
        c.prompt("http-failure", "http-root", "classify HTTP")
        retry = c.event("retry.scheduled", lambda e: e["sessionID"] == "http-failure")
        self.assertEqual(retry["code"], "PROVIDER_FAILED")
        self.assertEqual(c.terminal("http-failure", "http-root")["status"], "completed")
        self.assertNotIn("sensitive raw detail", json.dumps(c.history("http-failure")))

    def test_postoutput_text_and_valid_echo_continue_without_replay(self):
        c = self.client
        c.create("prior-text")
        partial = b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"partial text\"},\"finish_reason\":null}]}\n\n"
        text_gate = c.provider.add_partial_stream(
            partial, b"event: error\ndata: {\"error\":{\"message\":\"server busy\",\"code\":503}}\n\n"
        )
        c.provider.add()
        c.prompt("prior-text", "root", "must not retry after output")
        request, response = c.provider.received.get(timeout=10)
        self.assertEqual(request["model"], "m3b-public-test")
        self.assertEqual(request["messages"][-1]["content"], "must not retry after output")
        self.assertIsInstance(response, PartialStream)
        c.event("text.delta", lambda e: e["sessionID"] == "prior-text" and e["itemID"] == "root")
        text_gate.release()
        self.assertTrue(text_gate.done.wait(timeout=5))
        scheduled = c.event("retry.scheduled", lambda e: e["sessionID"] == "prior-text")
        self.assertEqual((scheduled["attempt"], scheduled["retryAttempt"], scheduled["mode"], scheduled["code"]),
                         (2, 2, "continue", "PROVIDER_PROTOCOL"))
        terminal = c.terminal("prior-text", "root")
        c.event("execution.period.settled", lambda e: e["sessionID"] == "prior-text")
        history = c.history("prior-text")
        messages = history["messages"]
        next_request, next_response = c.provider.received.get(timeout=10)
        self.assertEqual(next_request["model"], "m3b-public-test")
        self.assertEqual(next_response[0], 200)
        self.assertEqual(terminal["status"], "completed")
        self.assertEqual([message["role"] for message in messages], ["user", "assistant", "user", "assistant"])
        self.assertEqual(messages[0]["content"], "must not retry after output")
        self.assertEqual(messages[1]["content"], "partial text")
        self.assertEqual(messages[1]["finish"], "error")
        self.assertEqual(messages[1]["error"], {"code": "PROVIDER_PROTOCOL"})
        self.assertEqual(messages[2]["type"], "synthetic")
        self.assertEqual(messages[2]["content"], "The previous response was interrupted. Continue from where you left off without repeating completed content.")
        self.assertNotIn("itemID", messages[2])
        self.assertEqual(messages[3]["content"], "ok")
        self.assertNotEqual(messages[1]["id"], messages[3]["id"])
        self.assertEqual(history["lastExecution"]["steps"], 1)
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
        self.assertEqual(len(c.provider.requests), 2)
        self.assertEqual([message["role"] for message in next_request["messages"][-3:]], ["user", "assistant", "user"])
        self.assertEqual([message["content"] for message in next_request["messages"][-3:]], [
            "must not retry after output", "partial text",
            "The previous response was interrupted. Continue from where you left off without repeating completed content.",
        ])

        c.create("tool-output")
        call = {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "recognized-call", "type": "function", "function": {"name": "echo", "arguments": "{\"text\":\"hello\"}"}}]}, "finish_reason": None}]}
        tool_gate = c.provider.add_partial_stream(
            b"data: " + json_bytes(call) + b"\n\n",
            b"event: error\ndata: {\"error\":{\"message\":\"server busy\",\"code\":503}}\n\n",
        )
        c.provider.add()
        c.prompt("tool-output", "tool-root", "do not execute after provider error")
        request, response = c.provider.received.get(timeout=10)
        self.assertEqual(request["model"], "m3b-public-test")
        self.assertEqual(request["messages"][-1]["content"], "do not execute after provider error")
        self.assertIsInstance(response, PartialStream)
        tool_gate.release()
        self.assertTrue(tool_gate.done.wait(timeout=5))
        scheduled = c.event("retry.scheduled", lambda e: e["sessionID"] == "tool-output")
        self.assertEqual((scheduled["attempt"], scheduled["retryAttempt"], scheduled["mode"], scheduled["code"]),
                         (2, 2, "continue", "PROVIDER_PROTOCOL"))
        terminal = c.terminal("tool-output", "tool-root")
        c.event("execution.period.settled", lambda e: e["sessionID"] == "tool-output")
        history = c.history("tool-output")
        next_request, next_response = c.provider.received.get(timeout=10)
        self.assertEqual(next_request["model"], "m3b-public-test")
        self.assertEqual(next_response[0], 200)
        self.assertEqual(terminal["status"], "completed")
        self.assertEqual([message["role"] for message in history["messages"]], ["user", "assistant", "tool", "user", "assistant"])
        self.assertEqual(history["messages"][0]["content"], "do not execute after provider error")
        tool_messages = [message for message in history["messages"] if message.get("role") == "tool"]
        self.assertEqual(len(tool_messages), 1)
        self.assertEqual((tool_messages[0]["tool_call_id"], tool_messages[0]["content"]), ("recognized-call", "JS:hello"))
        failed = history["messages"][1]
        synthetic = history["messages"][3]
        successful = history["messages"][4]
        self.assertEqual(failed["finish"], "error")
        self.assertEqual(failed["error"], {"code": "PROVIDER_PROTOCOL"})
        self.assertEqual(synthetic["type"], "synthetic")
        self.assertEqual(synthetic["content"], "The previous response was interrupted. Continue from where you left off without repeating completed content.")
        self.assertNotIn("itemID", synthetic)
        self.assertEqual(successful["content"], "ok")
        self.assertNotEqual(failed["id"], successful["id"])
        self.assertEqual(history["lastExecution"]["steps"], 1)
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
        self.assertEqual(len(c.provider.requests), 4)
        next_messages = next_request["messages"]
        call_message = next(message for message in next_messages if message.get("role") == "assistant" and message.get("tool_calls"))
        linked_result = next(message for message in next_messages if message.get("role") == "tool" and message.get("tool_call_id") == "recognized-call")
        continuation = next(message for message in next_messages if message.get("role") == "user" and message.get("content") == "The previous response was interrupted. Continue from where you left off without repeating completed content.")
        root_input = next(message for message in next_messages if message.get("role") == "user" and message.get("content") == "do not execute after provider error")
        self.assertLess(next_messages.index(call_message), next_messages.index(linked_result))
        self.assertLess(next_messages.index(linked_result), next_messages.index(continuation))
        self.assertLess(next_messages.index(root_input), next_messages.index(call_message))
        tool_events = []
        while True:
            try:
                name, event = c.seen_events.get_nowait()
            except queue.Empty:
                break
            if name == "tool.completed" and event.get("sessionID") == "tool-output" and event.get("callID") == "recognized-call":
                tool_events.append(event)
        self.assertEqual(len(tool_events), 1)

    def test_empty_text_role_usage_and_comments_do_not_close_retry_gate(self):
        c = self.client
        c.create("empty-output")
        body = (b": keepalive\n\n"
                b"data: {\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":\"\"},\"finish_reason\":null}]}\n\n"
                b"data: {\"choices\":[],\"usage\":{\"total_tokens\":0}}\n\n"
                b"event: error\ndata: {\"error\":{\"message\":\"server busy\",\"code\":503}}\n\n")
        c.provider.add(200, body)
        c.provider.add()
        c.prompt("empty-output", "root", "ignore empty output fragments")
        retry = c.event("retry.scheduled", lambda e: e["sessionID"] == "empty-output")
        self.assertEqual(retry["code"], "PROVIDER_PROTOCOL")
        self.assertEqual(c.terminal("empty-output", "root")["status"], "completed")

    def test_finish_reason_errors_retry_before_output_and_unsupported_channels_do_not(self):
        c = self.client
        for index, reason in enumerate(("error", "network_error", "unknown-finish")):
            session, item = f"finish{index}", f"finish-item{index}"
            c.create(session)
            row = {"choices": [{"index": 0, "delta": {}, "finish_reason": reason}]}
            c.provider.add(200, b"data: " + json_bytes(row) + b"\n\ndata: [DONE]\n\n")
            c.provider.add()
            c.prompt(session, item, "retry finish reason")
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
            self.assertEqual(retry["code"], "PROVIDER_PROTOCOL", reason)
            self.assertEqual(c.terminal(session, item)["status"], "completed", reason)

        for index, field in enumerate(("reasoning", "refusal")):
            session, item = f"unsupported-{index}", f"unsupported-item{index}"
            c.create(session)
            row = {"choices": [{"index": 0, "delta": {field: "unsupported channel"}, "finish_reason": None}]}
            c.provider.add(200, b"data: " + json_bytes(row) + b"\n\ndata: [DONE]\n\n",
                           {"x-should-retry": "true"})
            c.prompt(session, item, "unsupported channel must be terminal")
            terminal = c.terminal(session, item)
            self.assertEqual((terminal["status"], terminal["reason"]), ("failed", "PROVIDER_PROTOCOL"), field)
            self.assertEqual(len(c.provider.requests), index + 7)

        c.create("malformed-protocol")
        c.provider.add(200, b"data: {invalid json}\n\n", {"x-should-retry": "true"})
        c.prompt("malformed-protocol", "malformed-item", "malformed stream is terminal")
        terminal = c.terminal("malformed-protocol", "malformed-item")
        self.assertEqual((terminal["status"], terminal["reason"]), ("failed", "PROVIDER_PROTOCOL"))
        self.assertEqual(len(c.provider.requests), 9)

    def test_tool_failure_and_active_interrupt_never_retry(self):
        c = self.client
        c.create("tool-failure")
        call = {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "bad-args", "type": "function",
                                                                          "function": {"name": "echo", "arguments": "not-json"}}]},
                             "finish_reason": "tool_calls"}]}
        c.provider.add(200, b"data: " + json_bytes(call) + b"\n\ndata: [DONE]\n\n", {"x-should-retry": "true"})
        c.prompt("tool-failure", "bad-args-root", "invalid tool arguments")
        tool_request, tool_response = c.provider.received.get(timeout=10)
        self.assertEqual(tool_request["model"], "m3b-public-test")
        self.assertEqual(tool_response[0], 200)
        terminal = c.terminal("tool-failure", "bad-args-root")
        self.assertEqual((terminal["status"], terminal["reason"]), ("failed", "TOOL_FAILED"))
        self.assertEqual(len(c.provider.requests), 1)

        c.create("active-interrupt")
        gate = c.provider.gate()
        c.provider.add()
        c.prompt("active-interrupt", "interrupt-root", "interrupt held request")
        held_request, held_response = c.provider.received.get(timeout=10)
        self.assertEqual(held_request["model"], "m3b-public-test")
        self.assertIs(held_response, gate)
        status, reply = c.call("session.interrupt", "active-interrupt", ident="interrupt-active")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        self.assertEqual(c.terminal("active-interrupt", "interrupt-root")["status"], "interrupted")
        gate.release()
        self.assertTrue(gate.done.wait(timeout=5))
        self.assertEqual(len(c.provider.requests), 2)

    def test_preoutput_incomplete_stream_retries_and_postoutput_continues(self):
        c = self.client
        c.create("incomplete-empty")
        c.provider.add(200, b": comment only\n\n")
        c.provider.add()
        c.prompt("incomplete-empty", "empty-incomplete-item", "retry empty incomplete stream")
        retry = c.event("retry.scheduled", lambda e: e["sessionID"] == "incomplete-empty")
        self.assertEqual(retry["code"], "PROVIDER_PROTOCOL")
        self.assertEqual(c.terminal("incomplete-empty", "empty-incomplete-item")["status"], "completed")

        c.create("incomplete-text")
        text = b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"partial span\"},\"finish_reason\":null}]}\n\n"
        c.provider.add(200, text)
        c.provider.add()
        c.prompt("incomplete-text", "text-incomplete-item", "do not retry after text")
        continuation = c.event("retry.scheduled", lambda e: e["sessionID"] == "incomplete-text")
        self.assertEqual((continuation["attempt"], continuation["retryAttempt"], continuation["mode"], continuation["code"]),
                         (2, 2, "continue", "PROVIDER_PROTOCOL"))
        terminal_event = c.event("execution.completed", lambda e: e["sessionID"] == "incomplete-text"
                                 and e["itemID"] == "text-incomplete-item")
        c.event("execution.period.settled", lambda e: e["sessionID"] == "incomplete-text"
                and e["periodID"] == terminal_event["periodID"])
        terminal = c.history("incomplete-text")["lastExecution"]
        self.assertEqual(terminal["status"], "completed")
        history = c.history("incomplete-text")
        messages = history["messages"]
        self.assertEqual([x["role"] for x in messages], ["user", "assistant", "user", "assistant"])
        self.assertEqual(messages[0]["content"], "do not retry after text")
        self.assertEqual((messages[1]["content"], messages[1]["finish"], messages[1]["error"]["code"]),
                         ("partial span", "error", "PROVIDER_PROTOCOL"))
        self.assertEqual(messages[2]["type"], "synthetic")
        self.assertEqual(messages[3]["content"], "ok")
        self.assertNotEqual(messages[1]["id"], messages[3]["id"])
        self.assertEqual(history["lastExecution"]["steps"], 1)
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
        request_messages = c.provider.requests[-1]["messages"]
        self.assertEqual([message["role"] for message in request_messages[-3:]], ["user", "assistant", "user"])
        self.assertEqual([message["content"] for message in request_messages[-3:]], [
            "do not retry after text", "partial span",
            "The previous response was interrupted. Continue from where you left off without repeating completed content.",
        ])
        self.assertEqual(len(c.provider.requests), 4)

    def test_read_failure_retains_override_headers_and_is_protocol_failure(self):
        c = self.client
        c.create("read-override")
        role = b"data: {\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\"},\"finish_reason\":null}]}\n\n"
        c.provider.add_drop(body=role, headers={"x-should-retry": "false"})
        c.prompt("read-override", "root", "read failure no retry")
        terminal = c.terminal("read-override", "root")
        self.assertEqual(terminal["status"], "failed")
        self.assertEqual(len(c.provider.requests), 1)

        c.create("read-retry")
        c.provider.add_drop(body=role, headers={"X-Should-Retry": "true"})
        c.provider.add()
        c.prompt("read-retry", "retry-root", "read failure retry")
        retry = c.event("retry.scheduled", lambda e: e["sessionID"] == "read-retry")
        self.assertEqual(retry["code"], "PROVIDER_PROTOCOL")
        self.assertEqual(c.terminal("read-retry", "retry-root")["status"], "completed")

    def test_caller_deadline_covers_response_read_and_never_retries(self):
        c = self.client
        c.create("deadline")
        gate = c.provider.gate()
        c.provider.add(headers={"x-should-retry": "true"})
        c.prompt("deadline", "root", "deadline during response read")
        request, response = c.provider.received.get(timeout=5)
        self.assertEqual(request["model"], "m3b-public-test")
        self.assertIs(response, gate)
        self.assertEqual(c.terminal("deadline", "root")["status"], "failed")
        self.assertEqual(len(c.provider.requests), 1)
        gate.release()
        self.assertTrue(gate.done.wait(timeout=5))

    def test_backoff_is_outside_attempt_deadline_and_hint_caps_at_fifteen_minutes(self):
        c = self.client
        c.create("long-backoff")
        c.provider.add(503, json_bytes({"error": {"message": "server busy"}}),
                       {"x-should-retry": "true", "retry-after-ms": "6000"})
        c.provider.add()
        c.prompt("long-backoff", "root", "backoff outside request deadline")
        scheduled_at = time.monotonic()
        scheduled = c.event("retry.scheduled", lambda e: e["sessionID"] == "long-backoff")
        self.assertGreaterEqual(scheduled["delay"], 6000)
        c.terminal("long-backoff", "root")
        self.assertGreaterEqual(time.monotonic() - scheduled_at, 5.5)
        self.assertEqual(len(c.provider.requests), 2)

        c.create("hint-cap")
        c.provider.add(429, json_bytes({"error": {"message": "rate limit"}}),
                       {"x-should-retry": "true", "retry-after-ms": "900001"})
        c.prompt("hint-cap", "hint-root", "observe cap without waiting")
        scheduled = c.event("retry.scheduled", lambda e: e["sessionID"] == "hint-cap")
        self.assertEqual(scheduled["delay"], 900000)
        interrupted, reply = c.call("session.interrupt", "hint-cap", ident="interrupt-hint-cap")
        self.assertEqual(interrupted, 200)
        self.assertTrue(reply["ok"])
        self.assertEqual(c.terminal("hint-cap", "hint-root")["status"], "interrupted")
        self.assertEqual(len(c.provider.requests), 3)

    def test_eleven_attempt_budget_stops_before_request_twelve(self):
        c = self.client
        c.create("attempt-cap")
        for _ in range(11):
            c.provider.add(503, json_bytes({"error": {"message": "temporary outage"}}), {"x-should-retry": "true"})
        c.prompt("attempt-cap", "root", "exhaust per-step request budget")
        schedules = [c.event("retry.scheduled", lambda e: e["sessionID"] == "attempt-cap") for _ in range(10)]
        failed = c.event("execution.failed", lambda e: e["sessionID"] == "attempt-cap" and e["itemID"] == "root", timeout=120)
        c.event("execution.period.settled", lambda e: e["sessionID"] == "attempt-cap"
                and e["periodID"] == failed["periodID"], timeout=30)
        terminal = c.history("attempt-cap")["lastExecution"]
        self.assertEqual(terminal["status"], "failed")
        self.assertEqual(terminal["steps"], 1)
        self.assertEqual(terminal["physicalAttempts"], 11)
        self.assertEqual(terminal["reason"], "PROVIDER_FAILED")
        self.assertEqual(len(c.provider.requests), 11)
        self.assertTrue(all(event["code"] == "PROVIDER_FAILED" for event in schedules))
        self.assertEqual([event["attempt"] for event in schedules], list(range(2, 12)))
        schedules = [event for event in c.seen_events.queue
                     if event[0] == "retry.scheduled" and event[1].get("sessionID") == "attempt-cap"]
        self.assertEqual(len(schedules), 10)
        self.assertTrue(all(event[1]["code"] == "PROVIDER_FAILED" for event in schedules))

    def test_thirty_third_promotion_fails_before_physical_cap(self):
        c = self.new_client("promotions", recovery="managed")
        c.create("promotions")
        gates = []
        for index in range(32):
            gates.append(c.provider.gate())
            c.provider.add(200, sse_echo(f"echo-{index}", f"value-{index}"))
        c.prompt("promotions", "root", "count independent promotions")
        for index in range(31):
            request, response = c.provider.received.get(timeout=10)
            self.assertEqual(request["model"], "m3b-public-test")
            self.assertIs(response, gates[index])
            item = f"steer-{index}"
            status, reply = c.call("session.steer", "promotions", ident=f"steer-cmd-{index}", itemID=item, text=f"steer text {index}")
            self.assertEqual(status, 200)
            self.assertTrue(reply["ok"])
            gates[index].release()
            c.event("tool.completed", lambda e, index=index: e["sessionID"] == "promotions" and e["callID"] == f"echo-{index}")

        held_request, held_response = c.provider.received.get(timeout=10)
        self.assertEqual(held_request["model"], "m3b-public-test")
        self.assertIs(held_response, gates[31])
        c.kill_for_managed_recovery()
        gates[31].release()
        self.assertTrue(gates[31].done.wait(timeout=5))
        recovery_gate = c.provider.gate()
        c.provider.add(body=sse_text("finish at promotion boundary"))
        successor_gate = c.provider.gate()
        c.provider.add(body=sse_text("finish successor root"))
        c.restart_managed()
        recovered_request, recovered_response = c.provider.received.get(timeout=30)
        self.assertEqual(recovered_request["model"], "m3b-public-test")
        self.assertIs(recovered_response, recovery_gate)
        running = c.history("promotions")["lastExecution"]
        self.assertEqual((running["status"], running["steps"], running["physicalAttempts"]), ("running", 32, 33))
        self.assertEqual(len(c.provider.requests), 33)
        captured_events = c.seen_events
        status, reply = c.call("session.steer", "promotions", ident="steer-cmd-31", itemID="steer-31", text="steer text 31")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        recovery_gate.release()
        failure = c.event("execution.failed", lambda event: event.get("sessionID") == "promotions"
                          and event.get("itemID") == "root", timeout=20)
        self.assertEqual(failure["code"], "LIMIT_EXCEEDED")
        self.assertEqual((running["steps"], running["physicalAttempts"]), (32, 33))
        successor_request, response = c.provider.received.get(timeout=10)
        self.assertIs(response, successor_gate)
        self.assertEqual(successor_request["tool_choice"], "auto")
        self.assertEqual(len(c.provider.requests), 34)
        self.assertTrue(any(message.get("role") == "user" and message.get("content") == "steer text 31"
                            for message in successor_request["messages"]))
        successor_started = c.event("execution.started", lambda event: event.get("sessionID") == "promotions"
                                     and event.get("itemID") == "steer-31", timeout=10)
        self.assertNotEqual(successor_started["periodID"], failure["periodID"])
        successor_attempt = c.event("attempt.started", lambda event: event.get("sessionID") == "promotions"
                                    and event.get("itemID") == "steer-31", timeout=10)
        self.assertEqual((successor_attempt["step"], successor_attempt["physicalAttempt"]), (1, 1))
        successor_gate.release()
        c.event("execution.completed", lambda event: event.get("sessionID") == "promotions"
                and event.get("itemID") == "steer-31", timeout=10)
        c.call("session.awaitIdle", "promotions", ident="await-promotions-idle")
        settled = c.event("execution.period.settled", lambda event: event.get("sessionID") == "promotions"
                          and event.get("periodID") == successor_started["periodID"], timeout=10)
        self.assertEqual(settled["outcome"], "succeeded")
        self.assertEqual(len(c.provider.requests), 34)
        history = c.history("promotions")
        promoted = [message["itemID"] for message in history["messages"] if message["role"] == "user"]
        self.assertEqual(promoted, ["root", *[f"steer-{index}" for index in range(31)], "steer-31"])
        event_snapshot = []
        while True:
            try:
                event_snapshot.append(captured_events.get_nowait())
            except queue.Empty:
                break
        failure_index = next(index for index, (name, event) in enumerate(event_snapshot)
                             if name == "execution.failed" and event == failure)
        self.assertFalse(any(name == "attempt.started" and event.get("sessionID") == "promotions"
                             and event.get("itemID") == "root" and event.get("periodID") == failure["periodID"]
                             and event.get("physicalAttempt", 0) > 33 for name, event in event_snapshot))
        self.assertFalse(any(name == "attempt.started" and event.get("sessionID") == "promotions"
                             and event.get("itemID") == "root" and event.get("periodID") == failure["periodID"]
                             for name, event in event_snapshot[failure_index + 1:]))
        self.assertFalse(any(name == "inbox.promoted" and event.get("sessionID") == "promotions"
                             and event.get("itemID") == "root" and event.get("periodID") == failure["periodID"]
                             and "steer-31" in event.get("itemIDs", []) for name, event in event_snapshot))
        successor_promotions = [event for name, event in event_snapshot
                                if name == "inbox.promoted" and event.get("sessionID") == "promotions"
                                and event.get("itemID") == "steer-31"]
        self.assertEqual(len(successor_promotions), 1)
        self.assertEqual((successor_promotions[0]["itemIDs"], successor_promotions[0]["afterStep"], successor_promotions[0]["periodID"]),
                         (["steer-31"], 0, successor_started["periodID"]))

    def test_physical_128_cap_is_independent_of_promotion_and_step_attempt_caps(self):
        c = self.new_client("physical-cap", recovery="managed")
        c.create("physical-cap")
        gates = {}
        for step in range(1, 65):
            c.provider.add(503, json_bytes({"error": {"message": "temporary outage"}}), {"x-should-retry": "true"})
            if step % 3 == 0 or step == 64:
                gates[step] = c.provider.gate()
            c.provider.add(200, sse_echo(f"physical-call-{step}", f"physical-value-{step}"))
        c.prompt("physical-cap", "root", "reach physical request limit independently")

        for step in range(1, 65):
            first_request, first_response = c.provider.received.get(timeout=10)
            self.assertEqual(first_request["model"], "m3b-public-test")
            self.assertEqual(first_response[0], 503)
            started = c.event("attempt.started", lambda e, step=step: e["sessionID"] == "physical-cap" and e["attempt"] == 1)
            self.assertEqual(started["physicalAttempt"], (step - 1) * 2 + 1)
            c.event("retry.scheduled", lambda e: e["sessionID"] == "physical-cap")
            second_request, second_response = c.provider.received.get(timeout=15)
            self.assertEqual(second_request["model"], "m3b-public-test")
            if step in gates:
                self.assertIs(second_response, gates[step])
            else:
                self.assertEqual(second_response[0], 200)
            retried = c.event("attempt.started", lambda e, step=step: e["sessionID"] == "physical-cap" and e["attempt"] == 2)
            self.assertEqual(retried["physicalAttempt"], step * 2)
            if step % 3 == 0:
                status, reply = c.call("session.steer", "physical-cap", ident=f"physical-steer-{step}",
                                       itemID=f"physical-steer-{step}", text=f"continue after step {step}")
                self.assertEqual(status, 200)
                self.assertTrue(reply["ok"])
                gates[step].release()
            if step == 64:
                c.kill_for_managed_recovery()
                gates[step].release()
                self.assertTrue(gates[step].done.wait(timeout=5))
                c.restart_managed()
                deadline = time.monotonic() + 20
                history = c.history("physical-cap")
                while history["lastExecution"]["status"] == "running" and time.monotonic() < deadline:
                    time.sleep(0.05)
                    history = c.history("physical-cap")
                self.assertEqual((history["lastExecution"]["status"], history["lastExecution"]["reason"]),
                                 ("failed", "LIMIT_EXCEEDED"))
                self.assertEqual(history["lastExecution"]["physicalAttempts"], 128)
                break
            c.event("tool.completed", lambda e, step=step: e["sessionID"] == "physical-cap" and e["callID"] == f"physical-call-{step}")

        self.assertEqual(len(c.provider.requests), 128)
        history = c.history("physical-cap")
        self.assertEqual(sum(1 for message in history["messages"] if message["role"] == "user"), 22)
        self.assertEqual(history["inbox"], [])

    def test_managed_recovery_resumes_abandoned_request_and_saved_deadline(self):
        with self.subTest(phase="abandoned-request"):
            self._test_abandoned_request_recovery()
        with self.subTest(phase="saved-deadline"):
            self._test_saved_deadline_recovery()

    def _test_abandoned_request_recovery(self):
        abandoned = self.new_client("abandoned", recovery="managed")
        abandoned.create("abandoned")
        first_gate = abandoned.provider.gate()
        abandoned.provider.add()
        abandoned.prompt("abandoned", "root", "resume abandoned attempt")
        first_request, first_response = abandoned.provider.received.get(timeout=10)
        self.assertEqual(first_request["model"], "m3b-public-test")
        self.assertIs(first_response, first_gate)
        first = abandoned.event("attempt.started", lambda e: e["sessionID"] == "abandoned")
        self.assertEqual((first["step"], first["attempt"], first["physicalAttempt"]), (1, 1, 1))
        abandoned.kill_for_managed_recovery()
        first_gate.release()
        self.assertTrue(first_gate.done.wait(timeout=5))
        second_gate = abandoned.provider.gate()
        abandoned.provider.add()
        abandoned.restart_managed()
        request, response = abandoned.provider.received.get(timeout=30)
        self.assertEqual(request["model"], "m3b-public-test")
        self.assertIs(response, second_gate)
        abandoned.assert_no_observed_event("retry.scheduled", lambda e: e["sessionID"] == "abandoned", "abandoned")
        running = abandoned.history("abandoned")["lastExecution"]
        self.assertEqual((running["status"], running["steps"], running["physicalAttempts"]), ("running", 1, 2))
        second_gate.release()
        self.assertEqual(abandoned.terminal("abandoned", "root")["status"], "completed")

    def _test_saved_deadline_recovery(self):
        scheduled_client = self.new_client("saved-deadline", recovery="managed")
        scheduled_client.create("deadline-recovery")
        scheduled_client.provider.add(503, json_bytes({"error": {"message": "server busy"}}),
                                      {"x-should-retry": "true", "retry-after-ms": "60000"})
        scheduled_client.prompt("deadline-recovery", "deadline-root", "persist retry deadline")
        first_request, first_response = scheduled_client.provider.received.get(timeout=10)
        self.assertEqual(first_request["model"], "m3b-public-test")
        self.assertEqual(first_response[0], 503)
        schedule = scheduled_client.event("retry.scheduled", lambda e: e["sessionID"] == "deadline-recovery")
        self.assertEqual(schedule["attempt"], 2)
        self.assertEqual(schedule["delay"], 60000)
        self.assertIsInstance(schedule["at"], int)
        scheduled_client.kill_for_managed_recovery()
        next_gate = scheduled_client.provider.gate()
        scheduled_client.provider.add()
        scheduled_client.restart_managed()
        while True:
            event, value = scheduled_client.events.get(timeout=70)
            if event == "retry.scheduled" and value.get("sessionID") == "deadline-recovery":
                self.fail("managed retry recovery selected a new backoff")
            if event == "attempt.started" and value.get("sessionID") == "deadline-recovery" and value.get("attempt") == 2:
                self.assertEqual((value["step"], value["physicalAttempt"]), (1, 2))
                break
            if event == "_reader_error":
                self.fail("SSE reader ended during managed recovery")
        request, response = scheduled_client.provider.received.get(timeout=10)
        self.assertEqual(request["model"], "m3b-public-test")
        self.assertIs(response, next_gate)
        self.assertGreaterEqual(int(time.time() * 1000), schedule["at"])
        running = scheduled_client.history("deadline-recovery")["lastExecution"]
        self.assertEqual((running["status"], running["steps"], running["physicalAttempts"]), ("running", 1, 2))
        next_gate.release()
        self.assertEqual(scheduled_client.terminal("deadline-recovery", "deadline-root")["status"], "completed")

    def test_partial_crash_text_is_not_durable_before_managed_resume(self):
        c = self.new_client("partial-crash", recovery="managed")
        c.create("partial-crash")
        partial = b"data: {\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":\"uncommitted partial\"},\"finish_reason\":null}]}\n\n"
        suffix = b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\" tail\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"
        gate = c.provider.add_partial_stream(partial, suffix)
        c.prompt("partial-crash", "root", "crash after partial text")
        request, response = c.provider.received.get(timeout=10)
        self.assertEqual(request["model"], "m3b-public-test")
        self.assertIs(response.gate, gate)
        delta = c.event("text.delta", lambda e: e["sessionID"] == "partial-crash" and "uncommitted partial" in e["content"])
        self.assertIn("uncommitted partial", delta["content"])
        c.kill_for_managed_recovery()
        gate.release()
        self.assertTrue(gate.done.wait(timeout=5))
        resume_gate = c.provider.gate()
        c.provider.add(body=sse_text("recovered tail"))
        c.restart_managed()
        request, response = c.provider.received.get(timeout=30)
        self.assertEqual(request["model"], "m3b-public-test")
        self.assertIs(response, resume_gate)
        history = c.history("partial-crash")
        self.assertNotIn("uncommitted partial", json.dumps(history))
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
        resume_gate.release()
        self.assertEqual(c.terminal("partial-crash", "root")["status"], "completed")
        history = c.history("partial-crash")
        self.assertNotIn("uncommitted partial", json.dumps(history))
        self.assertIn("recovered tail", json.dumps(history))
        self.assertEqual(sum(1 for message in history["messages"] if message["role"] == "user"), 1)

    def test_recovery_attempt_budget_is_separate_from_physical_attempts(self):
        c = self.new_client("recovery-budget", recovery="managed", recovery_attempts=1)
        c.create("recovery-budget")
        first_gate = c.provider.gate()
        c.provider.add()
        c.prompt("recovery-budget", "root", "recover under independent budget")
        first_request, first_response = c.provider.received.get(timeout=10)
        self.assertEqual(first_request["model"], "m3b-public-test")
        self.assertIs(first_response, first_gate)
        c.kill_for_managed_recovery()
        first_gate.release()
        self.assertTrue(first_gate.done.wait(timeout=5))

        second_gate = c.provider.gate()
        c.provider.add()
        c.restart_managed()
        second_request, second_response = c.provider.received.get(timeout=30)
        self.assertEqual(second_request["model"], "m3b-public-test")
        self.assertIs(second_response, second_gate)
        running = c.history("recovery-budget")["lastExecution"]
        self.assertEqual((running["status"], running["steps"], running["physicalAttempts"]), ("running", 1, 2))
        c.kill_for_managed_recovery()
        second_gate.release()
        self.assertTrue(second_gate.done.wait(timeout=5))

        c.restart_managed()
        deadline = time.monotonic() + 15
        history = c.history("recovery-budget")
        while history["lastExecution"]["status"] == "running" and time.monotonic() < deadline:
            time.sleep(0.05)
            history = c.history("recovery-budget")
        self.assertEqual(history["lastExecution"]["status"], "failed")
        self.assertEqual(history["lastExecution"]["reason"], "RECOVERY_EXHAUSTED")
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
        self.assertEqual(len(c.provider.requests), 2)

    def test_abandoned_attempt_eleven_fails_before_recovery_request(self):
        c = self.new_client("abandoned-eleven", recovery="managed")
        c.create("abandoned-eleven")
        for _ in range(10):
            c.provider.add(503, json_bytes({"error": {"message": "temporary outage"}}), {"x-should-retry": "true"})
        gate = c.provider.gate()
        c.provider.add()
        c.prompt("abandoned-eleven", "root", "abandon the last allowed attempt")
        schedules = []
        for request_index in range(10):
            request, response = c.provider.received.get(timeout=15)
            self.assertEqual(request["model"], "m3b-public-test")
            self.assertEqual(response[0], 503)
            scheduled = c.event("retry.scheduled", lambda e, request_index=request_index:
                                e["sessionID"] == "abandoned-eleven" and e["attempt"] == request_index + 2)
            schedules.append(scheduled)
            self.assertGreaterEqual(scheduled["delay"], 0)
        request, response = c.provider.received.get(timeout=20)
        self.assertEqual(request["model"], "m3b-public-test")
        self.assertIs(response, gate)
        running = c.history("abandoned-eleven")["lastExecution"]
        self.assertEqual((running["status"], running["steps"], running["physicalAttempts"]), ("running", 1, 11))
        c.close_for_reopen()
        gate.release()
        self.assertTrue(gate.done.wait(timeout=5))
        c.restart_managed()
        deadline = time.monotonic() + 30
        history = c.history("abandoned-eleven")
        while history["lastExecution"]["status"] == "running" and time.monotonic() < deadline:
            time.sleep(0.05)
            history = c.history("abandoned-eleven")
        self.assertEqual((history["lastExecution"]["status"], history["lastExecution"]["reason"]),
                         ("failed", "LIMIT_EXCEEDED"))
        self.assertEqual(history["lastExecution"]["steps"], 1)
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 11)
        status, idle = c.call("session.awaitIdle", "abandoned-eleven", ident="await-idle-eleven")
        self.assertEqual(status, 200)
        self.assertTrue(idle["ok"])
        self.assertIsNone(idle["result"])
        self.assertTrue(all(event["code"] == "PROVIDER_FAILED" for event in schedules))
        self.assertEqual([event["attempt"] for event in schedules], list(range(2, 12)))
        self.assertEqual(len(c.provider.requests), 11)
        self.assertTrue(c.provider.received.empty())

    def test_classifier_public_selector_and_context_families(self):
        cases = [
            ("code", {"code": "insufficient_quota"}),
            ("name-with-errors-array", {"name": "insufficient_quota", "errors": []}),
            ("error_type", {"error_type": "insufficient_quota"}),
            ("error-code", {"error": {"code": "insufficient_quota"}}),
            ("error-type", {"error": {"type": "insufficient_quota"}}),
            ("error-status", {"error": {"status": "insufficient_quota"}}),
            ("error-error_type", {"error": {"error_type": "insufficient_quota"}}),
            ("innererror", {"error": {"innererror": {"code": "insufficient_quota"}}}),
            ("metadata", {"error": {"metadata": {"error_type": "insufficient_quota"}}}),
            ("response-code", {"response": {"error": {"code": "insufficient_quota"}}}),
            ("response-error_type", {"response": {"error_type": "insufficient_quota"}}),
            ("exception-type", {"exception": {"type": "insufficient_quota"}}),
        ]
        for index, (name, body) in enumerate(cases):
            with self.subTest(selector=name):
                c = self.client
                session, item = f"sel{index}", f"item{index}"
                c.create(session)
                c.provider.add(500, json_bytes(body))
                c.prompt(session, item, "classify")
                terminal = c.terminal(session, item)
                self.assertEqual(terminal["status"], "failed")
                self.assertEqual(len(c.provider.requests), index + 1)

        controls = [
            ("unrecognized-path", {"unexpected": {"code": "insufficient_quota"}}),
            ("name-without-errors-array", {"name": "insufficient_quota", "errors": {}}),
            ("nonstring-selector", {"code": False}),
        ]
        for offset, (name, body) in enumerate(controls, len(cases)):
            session, item = f"sel{offset}", f"item{offset}"
            c.create(session)
            c.provider.add(500, json_bytes(body))
            c.provider.add()
            c.prompt(session, item, "unmatched selector control")
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
            self.assertEqual(retry["code"], "PROVIDER_FAILED", name)
            self.assertEqual(c.terminal(session, item)["status"], "completed")

    def test_classifier_precedence_and_retry_override_examples(self):
        c = self.client
        no_retry = [
            ("429-quota-code", 429, {"error": {"code": "insufficient_quota"}}, {}),
            ("429-quota-raw", 429, {"message": "usage limit exceeded"}, {}),
            ("400-context-explicit", 400, {"code": "context_length_exceeded"}, {"x-should-retry": "true"}),
            ("400-server-code", 400, {"code": "server_error"}, {}),
            ("503-override-false", 503, {"error": {"message": "server busy"}}, {"x-should-retry": "false"}),
        ]
        count = 0
        for name, status, body, headers in no_retry:
            session, item = f"class{count}", f"class-item{count}"
            c.create(session)
            c.provider.add(status, json_bytes(body), headers)
            c.prompt(session, item, name)
            terminal = c.terminal(session, item)
            self.assertEqual(terminal["status"], "failed", name)
            self.assertEqual(len(c.provider.requests), count + 1, name)
            count += 1

        retry_cases = [
            ("503-context-phrase", 503, {"error": {"message": "prompt is too long"}}, {}, None),
            ("413-payload-override", 413, {"message": "payload too large"},
             {"x-should-retry": "true", "retry-after-ms": "6000"}, None),
            ("401-override-no-hint", 401, {"error": {"message": "unauthorized"}},
             {"x-should-retry": "true", "retry-after-ms": "9000"}, None),
            ("429-rate-hint", 429, {"message": "rate increased too quickly"},
             {"retry-after-ms": "25"}, None),
        ]
        for name, status, body, headers, minimum_hint in retry_cases:
            session, item = f"class{count}", f"class-item{count}"
            c.create(session)
            c.provider.add(status, json_bytes(body), headers)
            c.provider.add()
            c.prompt(session, item, name)
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
            self.assertEqual(retry["code"], "PROVIDER_FAILED", name)
            self.assertGreaterEqual(retry["delay"], 1600, name)
            self.assertLessEqual(retry["delay"], 2400, name)
            if minimum_hint is not None:
                self.assertGreaterEqual(retry["delay"], minimum_hint, name)
            self.assertEqual(c.terminal(session, item)["status"], "completed", name)
            count += 2

        session, item = "class-sse", "class-sse-item"
        c.create(session)
        error = {"error": {"message": "provider server busy", "code": "server_error"}}
        c.provider.add(200, b"event: error\ndata: " + json_bytes(error) + b"\n\n")
        c.provider.add()
        c.prompt(session, item, "SSE server signal")
        retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
        self.assertEqual(retry["code"], "PROVIDER_PROTOCOL")
        self.assertEqual(c.terminal(session, item)["status"], "completed")

    def test_selected_messages_raw_body_and_gateway_label_are_public_inputs(self):
        c = self.client
        c.create("message-selection")
        c.provider.add(400, json_bytes({"error": {"message": "server busy"}, "message": "prompt is too long"}),
                       {"x-should-retry": "true"})
        c.prompt("message-selection", "selected", "selected error message wins")
        self.assertEqual(c.terminal("message-selection", "selected")["status"], "failed")
        self.assertEqual(len(c.provider.requests), 1)

        c.create("message-fallback")
        c.provider.add(400, json_bytes({"error": {"message": " "}, "message": "prompt is too long"}),
                       {"x-should-retry": "true"})
        c.prompt("message-fallback", "fallback", "top-level fallback")
        self.assertEqual(c.terminal("message-fallback", "fallback")["status"], "failed")
        self.assertEqual(len(c.provider.requests), 2)

        c.create("raw-context")
        c.provider.add(400, b"prompt is too long", {"x-should-retry": "true"})
        c.prompt("raw-context", "raw", "raw body classifier")
        self.assertEqual(c.terminal("raw-context", "raw")["status"], "failed")
        self.assertEqual(len(c.provider.requests), 3)

        c.create("gateway-context")
        c.provider.add(400, json_bytes({"error": {"message": "edge: [CONTEXT_LENGTH_EXCEEDED]"}}),
                       {"x-should-retry": "true"})
        c.prompt("gateway-context", "gateway", "gateway code classifier")
        self.assertEqual(c.terminal("gateway-context", "gateway")["status"], "failed")
        self.assertEqual(len(c.provider.requests), 4)

    def test_context_policy_quota_auth_rate_and_invalid_code_families(self):
        c = self.client
        no_retry = [
            (400, "context_length_exceeded", True),
            (400, "model_context_window_exceeded", True),
            (400, "request_too_large", True),
            (500, "content_filter", False),
            (500, "content_moderation", False),
            (500, "responsibleaipolicyviolation", False),
            (500, "content_policy_violation", False),
            (500, "image_content_policy_violation", False),
            (500, "refusal", False),
            (500, "insufficient_quota", False),
            (500, "usage_not_included", False),
            (500, "billing_error", False),
            (500, "GoUsageLimitError", False),
            (500, "FreeUsageLimitError", False),
            (500, "CreditLimitExceeded", False),
            (500, "authentication_error", False),
            (500, "permission_error", False),
            (400, "invalid_prompt", False),
            (400, "invalid_request_error", False),
            (400, "ValidationException", False),
        ]
        for index, (status, code, override) in enumerate(no_retry):
            session, item = f"codes{index}", f"code-item{index}"
            c.create(session)
            headers = {"x-should-retry": "true"} if override else {}
            c.provider.add(status, json_bytes({"code": code}), headers)
            c.prompt(session, item, f"code family {code}")
            self.assertEqual(c.terminal(session, item)["status"], "failed", code)
            self.assertEqual(len(c.provider.requests), index + 1, code)

        rate_codes = ["rate_limit_exceeded", "too_many_requests", "ThrottlingException"]
        for index, code in enumerate(rate_codes):
            session, item = f"rate-code{index}", f"rate-item{index}"
            c.create(session)
            before = len(c.provider.requests)
            c.provider.add(400, json_bytes({"code": code}))
            c.provider.add()
            c.prompt(session, item, "rate code classification")
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
            self.assertEqual(retry["code"], "PROVIDER_FAILED")
            self.assertEqual(c.terminal(session, item)["status"], "completed")
            self.assertEqual(len(c.provider.requests) - before, 2, code)

        quota_text = ["insufficient quota", "quota exceeded", "budget exceeded", "usage limit"]
        for index, phrase in enumerate(quota_text):
            session, item = f"quota-text{index}", f"quota-item{index}"
            c.create(session)
            before = len(c.provider.requests)
            c.provider.add(429, json_bytes({"message": phrase}))
            c.prompt(session, item, "quota phrase classification")
            self.assertEqual(c.terminal(session, item)["status"], "failed", phrase)
            self.assertEqual(len(c.provider.requests) - before, 1, phrase)
            self.assertEqual(len(c.provider.requests), 27 + index, phrase)

    def test_rate_and_server_text_families_have_public_retry_outcomes(self):
        c = self.client
        rate_phrases = ["rate increased too quickly", "rate-limit", "too many requests", "too_many requests"]
        for index, phrase in enumerate(rate_phrases):
            session, item = f"rate-text{index}", f"rate-text-item{index}"
            c.create(session)
            c.provider.add(400, json_bytes({"message": phrase}))
            c.provider.add()
            c.prompt(session, item, "rate text classification")
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
            self.assertEqual(retry["code"], "PROVIDER_FAILED", phrase)
            self.assertEqual(c.terminal(session, item)["status"], "completed", phrase)

        server_phrases = [
            "try again", "please retry the request", "you can retry this request", "try your request again",
            "currently at capacity", "overloaded", "temporarily unavailable", "service-unavailable",
            "internal_error", "server busy", "server is busy", "provider returned an error",
            "resource exhausted", "upstream connect", "upstream connection", "upstream request",
            "request buffer limit while retrying upstream",
        ]
        for index, phrase in enumerate(server_phrases):
            session, item = f"server-text{index}", f"server-text-item{index}"
            c.create(session)
            error = {"error": {"message": phrase}}
            c.provider.add(200, b"event: error\ndata: " + json_bytes(error) + b"\n\n")
            c.provider.add()
            c.prompt(session, item, "server text classification")
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
            self.assertEqual(retry["code"], "PROVIDER_PROTOCOL", phrase)
            self.assertEqual(c.terminal(session, item)["status"], "completed", phrase)

    def test_server_code_family_has_public_retry_outcome(self):
        c = self.client
        codes = ["api_error", "internal_error", "internalserverexception", "modelstreamerrorexception",
                 "overloaded_error", "server_error", "server_is_overloaded", "slow_down",
                 "serviceunavailableexception", "resource_exhausted", "provider_unavailable"]
        for index, code in enumerate(codes):
            session, item = f"server-code{index}", f"server-code-item{index}"
            c.create(session)
            error = {"error": {"message": "synthetic failure", "code": code}}
            c.provider.add(200, b"event: error\ndata: " + json_bytes(error) + b"\n\n")
            c.provider.add()
            c.prompt(session, item, "server code classification")
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
            self.assertEqual(retry["code"], "PROVIDER_PROTOCOL", code)
            self.assertEqual(c.terminal(session, item)["status"], "completed", code)

    def test_all_context_text_patterns_and_exclusions_are_nonretryable(self):
        patterns = [
            "prompt is too long", "input is too long for requested model", "exceeds the context window",
            "exceeds the models maximum context length of 1,024 tokens", "input token count 10 exceeds the maximum",
            "tokens in request more than max tokens allowed", "maximum prompt length is 12",
            "reduce the length of the messages", "maximum context length is 12 tokens",
            "exceeds the maximum allowed input length of 12 tokens", "input (12 tokens) is longer than the model's context length (10 tokens)",
            "exceeds the limit of 12", "exceeds the available context size", "greater than the context length",
            "context window exceeds limit", "exceeded model token limit", "context_length_exceeded",
            "context length is only 12 tokens", "input length of 14 exceeds the context length",
            "prompt too long; exceeded max context length", "too large for model with 12 maximum context length",
            "prompt has 12 tokens, but the configured context size is 10 tokens", "model_context_window_exceeded",
            "range of input length should be", "too many tokens", "token limit exceeded", "request_too_large",
            "400 (no body)", "413 status code (no body)",
        ]
        c = self.client
        for index, phrase in enumerate(patterns):
            session, item = f"ctx{index}", f"item{index}"
            c.create(session)
            c.provider.add(400, json_bytes({"message": phrase}), {"x-should-retry": "true"})
            c.prompt(session, item, "context case")
            self.assertEqual(c.terminal(session, item)["status"], "failed", phrase)
            self.assertEqual(len(c.provider.requests), index + 1, phrase)

        exclusions = ["throttling error: prompt is too long", "service unavailable: exceeds the context window",
                      "rate limit: prompt is too long", "too many requests; prompt is too long"]
        expected_requests = len(patterns)
        for offset, phrase in enumerate(exclusions, len(patterns)):
            session, item = f"ctx{offset}", f"item{offset}"
            c.create(session)
            c.provider.add(400, json_bytes({"message": phrase}), {"x-should-retry": "true"})
            c.provider.add()
            c.prompt(session, item, "excluded context case")
            scheduled = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
            self.assertEqual(scheduled["code"], "PROVIDER_FAILED", phrase)
            self.assertEqual(c.terminal(session, item)["status"], "completed", phrase)
            expected_requests += 2
            self.assertEqual(len(c.provider.requests), expected_requests, phrase)

    def test_logical_max_one_retry_does_not_consume_another_step(self):
        c = self.new_client("max-one", max_steps=1)
        c.create("one")
        c.provider.add(503, json_bytes({"error": {"message": "temporary outage"}}), {"x-should-retry": "true"})
        c.provider.add()
        c.prompt("one", "root", "one logical step")
        first = c.event("attempt.started", lambda e: e["sessionID"] == "one")
        self.assertEqual(first["step"], 1)
        c.event("retry.scheduled", lambda e: e["sessionID"] == "one")
        second = c.event("attempt.started", lambda e: e["sessionID"] == "one" and e["attempt"] == 2)
        self.assertEqual(second["step"], 1)
        self.assertEqual(c.terminal("one", "root")["status"], "completed")
        history = c.history("one")
        self.assertEqual(history["lastExecution"]["steps"], 1)
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
        self.assertEqual(len(c.provider.requests), 2)

    def test_retry_then_echo_continuation_keeps_retry_in_step_one(self):
        c = self.new_client("echo-continuation", max_steps=2, tool_policy="echo-once")
        c.create("echo")
        c.provider.add(503, json_bytes({"error": {"message": "server busy"}}), {"x-should-retry": "true"})
        echo_chunk = {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "call-1", "type": "function", "function": {"name": "echo", "arguments": "{\"text\":\"hello\"}"}}]}, "finish_reason": "tool_calls"}]}
        c.provider.add(200, b"data: " + json_bytes(echo_chunk) + b"\n\ndata: [DONE]\n\n")
        c.provider.add()
        c.prompt("echo", "root", "echo then finish")
        req1 = c.provider.received.get(timeout=5)[0]
        self.assertEqual(req1["tool_choice"], {"type": "function", "function": {"name": "echo"}})
        c.event("retry.scheduled", lambda e: e["sessionID"] == "echo")
        req2 = c.provider.received.get(timeout=8)[0]
        self.assertEqual(req2["tool_choice"], {"type": "function", "function": {"name": "echo"}})
        completed_tool = c.event("tool.completed", lambda e: e["sessionID"] == "echo" and e["callID"] == "call-1")
        req3 = c.provider.received.get(timeout=8)[0]
        self.assertEqual(req3["tool_choice"], "none")
        self.assertEqual(c.terminal("echo", "root")["status"], "completed")
        history = c.history("echo")
        self.assertEqual(completed_tool["callID"], "call-1")
        self.assertEqual(sum(1 for name, event in c.seen_events.queue
                             if name == "tool.completed" and event.get("sessionID") == "echo"), 1)
        users = [message for message in history["messages"] if message["role"] == "user"]
        self.assertEqual([(message["itemID"], message["content"]) for message in users], [("root", "echo then finish")])
        tools = [message for message in history["messages"] if message.get("role") == "tool"]
        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0]["tool_call_id"], "call-1")
        self.assertEqual(history["lastExecution"]["steps"], 2)
        self.assertEqual(history["lastExecution"]["physicalAttempts"], 3)

    def test_logical_steer_resets_allowance_before_second_tool_call(self):
        c = self.new_client("logical-steer-echo", max_steps=2, tool_policy="auto", accounting="logical")
        c.create("logical-steer")
        gate = c.provider.gate()
        c.provider.add(200, sse_echo("call-before-steer", "before"))
        c.provider.add(200, sse_echo("call-after-steer", "after"))
        c.provider.add()
        c.prompt("logical-steer", "root", "initial user")
        first_request, response = c.provider.received.get(timeout=10)
        self.assertIs(response, gate)
        self.assertEqual(first_request["tool_choice"], "auto")
        self.assertTrue(any(tool.get("function", {}).get("name") == "echo" for tool in first_request["tools"]))
        self.assertNotIn("CRITICAL - MAXIMUM STEPS REACHED", json.dumps(first_request["messages"]))
        period_started = c.event("execution.period.started", lambda event: event.get("sessionID") == "logical-steer")
        c.prompt("logical-steer", "followup", "second user")
        self.assertEqual(len(c.provider.requests), 1)
        self.assertFalse(gate.open.is_set())
        gate.release()
        self.assertTrue(gate.done.wait(timeout=5))

        completed = [c.event("tool.completed", lambda event, call_id=call_id: event.get("sessionID") == "logical-steer" and event.get("callID") == call_id)
                     for call_id in ("call-before-steer", "call-after-steer")]
        second_request = c.provider.received.get(timeout=10)[0]
        self.assertEqual(second_request["tool_choice"], "auto")
        self.assertTrue(any(tool.get("function", {}).get("name") == "echo" for tool in second_request["tools"]))
        self.assertNotIn("CRITICAL - MAXIMUM STEPS REACHED", json.dumps(second_request["messages"]))
        self.assertLess(
            max(index for index, message in enumerate(second_request["messages"])
                if message.get("role") == "tool" and message.get("tool_call_id") == "call-before-steer"),
            next(index for index, message in enumerate(second_request["messages"])
                 if message.get("role") == "user" and message.get("content") == "second user"),
        )
        third_request = c.provider.received.get(timeout=10)[0]
        self.assertEqual(third_request["tool_choice"], "none")
        self.assertEqual(json.dumps(third_request["messages"]).count("CRITICAL - MAXIMUM STEPS REACHED"), 1)
        for call_id, value in (("call-before-steer", "JS:before"), ("call-after-steer", "JS:after")):
            self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == call_id
                                and message.get("content") == value for message in third_request["messages"]))

        terminal = c.terminal("logical-steer", "root")
        self.assertEqual(terminal["status"], "completed")
        self.assertEqual(len(c.provider.requests), 3)
        settled = c.event("execution.period.settled", lambda event: event.get("sessionID") == "logical-steer"
                          and event.get("periodID") == period_started["periodID"])
        self.assertEqual(settled["outcome"], "succeeded")
        self.assertTrue(all(event.get("periodID") == period_started["periodID"] for event in completed))
        self.assertEqual([event["callID"] for event in completed], ["call-before-steer", "call-after-steer"])
        self.assertEqual(sum(1 for name, event in c.seen_events.queue
                             if name == "tool.completed" and event.get("sessionID") == "logical-steer"), 2)
        self.assertEqual(sum(1 for name, event in c.seen_events.queue
                             if name == "execution.started" and event.get("sessionID") == "logical-steer"), 1)
        self.assertEqual(sum(1 for name, event in c.seen_events.queue
                             if name == "execution.period.started" and event.get("sessionID") == "logical-steer"
                             and event.get("periodID") == period_started["periodID"]), 1)
        self.assertEqual(sum(1 for name, event in c.seen_events.queue
                             if name == "execution.period.settled" and event.get("sessionID") == "logical-steer"
                             and event.get("periodID") == period_started["periodID"]), 1)
        self.assertEqual(sum(1 for name, event in c.seen_events.queue
                             if name == "execution.completed" and event.get("sessionID") == "logical-steer"
                             and event.get("periodID") == period_started["periodID"]), 1)
        history = c.history("logical-steer")
        users = [message for message in history["messages"] if message.get("role") == "user"]
        self.assertEqual([(message["itemID"], message["content"]) for message in users],
                         [("root", "initial user"), ("followup", "second user")])
        calls = [message for message in history["messages"] if message.get("role") == "assistant" and message.get("tool_calls")]
        results = [message for message in history["messages"] if message.get("role") == "tool"]
        self.assertEqual([call["tool_calls"][0]["id"] for call in calls], ["call-before-steer", "call-after-steer"])
        self.assertEqual([(message["tool_call_id"], message["content"]) for message in results],
                         [("call-before-steer", "JS:before"), ("call-after-steer", "JS:after")])
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "ok"
                            for message in history["messages"]))
        self.assertEqual(history["inbox"], [])
        self.assertEqual((history["lastExecution"]["status"], history["lastExecution"]["steps"],
                          history["lastExecution"]["physicalAttempts"]), ("completed", 3, 3))
        self.assertNotIn("CRITICAL - MAXIMUM STEPS REACHED", json.dumps(history))

    def test_attempt_schedule_has_bounded_integer_delay_and_classification(self):
        c = self.client
        c.create("schedule")
        c.provider.add(429, json_bytes({"error": {"message": "too many requests"}}),
                       {"Retry-After-Ms": "25", "x-should-retry": "true"})
        c.provider.add()
        c.prompt("schedule", "root", "observe schedule")
        event = c.event("retry.scheduled", lambda e: e["sessionID"] == "schedule")
        self.assertEqual(event["attempt"], 2)
        self.assertIsInstance(event["delay"], int)
        self.assertGreaterEqual(event["delay"], 25)
        self.assertGreaterEqual(event["delay"], 1600)
        self.assertLessEqual(event["delay"], 2400)
        self.assertIsInstance(event["at"], int)
        self.assertLessEqual(abs(event["at"] - int(time.time() * 1000) - event["delay"]), 2000)
        self.assertEqual(event["code"], "PROVIDER_FAILED")
        self.assertEqual(c.terminal("schedule", "root")["status"], "completed")

    def test_retry_after_numeric_precedence_and_date_hints(self):
        c = self.client
        cases = [
            ("empty", {"retry-after-ms": ""}, 0, 2400),
            ("whitespace", {"retry-after-ms": "   "}, 0, 2400),
            ("negative", {"retry-after-ms": "-5"}, 0, 2400),
            ("hex", {"retry-after-ms": "0x10"}, 0, 2400),
            ("binary", {"retry-after-ms": "0b1010"}, 0, 2400),
            ("exponent-ms", {"retry-after-ms": "2e3"}, 2000, 2400),
            ("precedence", {"retry-after-ms": "0", "retry-after": "30"}, 0, 2400),
            ("seconds", {"retry-after": "3e0"}, 3000, 4000),
            ("invalid-ms-seconds", {"retry-after-ms": "NaN", "retry-after": "3"}, 3000, 4000),
        ]
        for index, (name, headers, minimum, maximum) in enumerate(cases):
            session, item = f"hint{index}", f"hint-item{index}"
            c.create(session)
            c.provider.add(429, json_bytes({"message": "rate limit"}), headers)
            c.prompt(session, item, name)
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session)
            self.assertGreaterEqual(retry["delay"], minimum, name)
            self.assertLessEqual(retry["delay"], maximum, name)
            status, reply = c.call("session.interrupt", session, ident=f"hint-interrupt-{index}")
            self.assertEqual(status, 200)
            self.assertTrue(reply["ok"])
            self.assertEqual(c.terminal(session, item)["status"], "interrupted")

        session, item = "hint-date", "hint-date-item"
        c.create(session)
        date_request_baseline = len(c.provider.requests)
        c.provider.add_date_hint()
        c.date_retry_event_observations = queue.Queue()
        timing = {"sessionID": session, "itemID": item, "commandID": f"prompt-{item}",
                  "interruptCommandID": "hint-date-interrupt", "provider_request_count_before": date_request_baseline}
        try:
            timing["command_dispatch"] = clock_window()
            c.prompt(session, item, "HTTP date hint")
            timing["command_response"] = clock_window()
            provider_observation = c.provider.date_observations.get(timeout=5)
            timing["header_generation"] = provider_observation["header_generation"]
            timing["response_emission"] = provider_observation["response_emission"]
            timing["retry_after"] = provider_observation["header"]
            target = email.utils.parsedate_to_datetime(timing["retry_after"])
            timing["target_epoch_ms"] = math.ceil(target.timestamp() * 1000)
            retry = c.event("retry.scheduled", lambda e: e["sessionID"] == session and e["attempt"] == 2)
            timing["retry_event_queue_consumption"] = clock_window()
            observed_retry, reader_observation = c.date_retry_event_observations.get(timeout=5)
            timing["retry_event_reader_observation"] = reader_observation
            self.assertEqual(observed_retry, retry)
            header_start, header_end = timing["header_generation"]
            emission_before, emission_after = timing["response_emission"]
            reader_receipt = timing["retry_event_reader_observation"]
            queue_consumption = timing["retry_event_queue_consumption"]
            self.assertLessEqual(header_end["monotonic"], emission_before["monotonic"],
                                 "fixture timing: header generation did not precede response emission")
            self.assertLessEqual(emission_before["monotonic"], reader_receipt["monotonic"],
                                 "fixture timing: response emission did not precede retry event receipt")
            self.assertLessEqual(reader_receipt["monotonic"], queue_consumption["monotonic"],
                                 "fixture timing: event reader observation did not precede queue consumption")
            ordered_windows = [timing["command_dispatch"], header_start, emission_before, reader_receipt, queue_consumption]
            for start, end in zip(ordered_windows, ordered_windows[1:]):
                wall_elapsed = clock_elapsed(start, end, "wall")
                monotonic_elapsed = clock_elapsed(start, end, "monotonic")
                self.assertLessEqual(max(wall_elapsed[0], monotonic_elapsed[0]),
                                     min(wall_elapsed[1], monotonic_elapsed[1]),
                                     "fixture timing: wall and monotonic clock intervals disagree")
            timing["retry_event_delay"] = retry["delay"]
            timing["retry_event_at"] = retry["at"]
            timing["provider_request_count_after_retry"] = len(c.provider.requests)
            timing["provider_request_delta_after_retry"] = timing["provider_request_count_after_retry"] - date_request_baseline
            timing["date_lower_bound_wall_seconds"] = emission_before["wall_before"]
            timing["retry_receipt_upper_bound_wall_seconds"] = reader_receipt["wall_after"]
            lower = math.ceil(max(1600, min(900000, max(0, timing["target_epoch_ms"] - math.ceil(timing["retry_receipt_upper_bound_wall_seconds"] * 1000)))))
            upper = math.ceil(max(2400, min(900000, max(0, timing["target_epoch_ms"] - math.floor(timing["date_lower_bound_wall_seconds"] * 1000)))))
            timing["derived_lower_ms"] = lower
            timing["derived_upper_ms"] = upper
            self.assertGreater(timing["target_epoch_ms"] - math.ceil(timing["retry_receipt_upper_bound_wall_seconds"] * 1000), 2400,
                               "fixture timing: date hint did not dominate retry jitter")
            self.assertLessEqual(lower, upper, "fixture timing: derived date interval is inverted")
            self.assertGreaterEqual(retry["delay"], lower)
            self.assertLessEqual(retry["delay"], upper)
            self.assertEqual(timing["provider_request_delta_after_retry"], 1)
            status, reply = c.call("session.interrupt", session, ident="hint-date-interrupt")
            self.assertEqual(status, 200)
            self.assertTrue(reply["ok"])
            self.assertEqual(c.terminal(session, item)["status"], "interrupted")
            timing["provider_request_count_after_interrupt"] = len(c.provider.requests)
            timing["provider_request_delta_after_interrupt"] = timing["provider_request_count_after_interrupt"] - date_request_baseline
            self.assertEqual(timing["provider_request_delta_after_interrupt"], 1)
        except Exception:
            try:
                c.call("session.interrupt", session, ident="hint-date-interrupt-cleanup")
            except Exception:
                pass
            raise
        finally:
            artifact_dir = os.environ.get("OPENCODE_DATE_ARTIFACTS")
            if artifact_dir:
                try:
                    Path(artifact_dir).mkdir(parents=True, exist_ok=True)
                    artifact = Path(artifact_dir) / "m3b-date-hint-result.json"
                    artifact.write_text(json.dumps(timing, indent=2, sort_keys=True))
                except OSError:
                    pass

    def test_old_claimed_physical_profile_survives_logical_mismatch(self):
        fixture = RUST / "e2e/fixtures/m3b-m3a.sqlite"
        if not fixture.is_file():
            self.fail("committed opaque M3A fixture is missing")
        provider = Provider(18081)
        held = provider.gate()
        rejected = None
        physical = None
        out = None
        err = None
        try:
            with tempfile.TemporaryDirectory(prefix="m3b-claim-") as name:
                db = Path(name) / "legacy.sqlite"
                shutil.copyfile(fixture, db)

                def command(accounting):
                    return [str(BIN), "serve", "--db", str(db), "--directory", "/tmp",
                            "--base-url", "http://127.0.0.1:18081/v1", "--model", "m3b-legacy",
                            "--bun", str(BUN), "--host", str(BRIDGE), "--timeout-ms", "60000",
                            "--max-steps", "4", "--tool-policy", "none", "--restart-recovery", "managed",
                            "--recovery-max-attempts", "10", "--max-active-sessions", "1",
                            "--step-accounting", accounting, "--port", "0"]

                env = dict(os.environ)
                env["OPENCODE_RUST_HTTP_TOKEN"] = TOKEN
                rejected = subprocess.Popen(command("logical"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
                stdout, _ = rejected.communicate(timeout=15)
                self.assertEqual(rejected.returncode, 1)
                self.assertEqual(stdout, b"")
                self.assertEqual(len(provider.requests), 0)

                out = (Path(name) / "physical.stdout").open("wb")
                err = (Path(name) / "physical.stderr").open("wb")
                physical = subprocess.Popen(command("physical"), stdout=out, stderr=err, stdin=subprocess.PIPE, env=env)
                ready = Client._wait_ready(Path(name) / "physical.stdout", physical)
                request, response = provider.received.get(timeout=15)
                self.assertEqual(request["model"], "m3b-legacy")
                self.assertIs(response, held)

                def call(op, ident):
                    data = json_bytes({"id": ident, "op": op, "sessionID": "m3b_legacy"})
                    req = urllib.request.Request(ready["url"] + "/experimental/m2/command", data=data,
                                                 headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}, method="POST")
                    with urllib.request.urlopen(req, timeout=5) as response:
                        return json.loads(response.read())

                history = call("session.history", "history")
                self.assertEqual(history["result"]["messages"][0]["content"], "m3b legacy root")
                self.assertEqual(history["result"]["lastExecution"]["status"], "running")
                self.assertEqual(history["result"]["lastExecution"]["steps"], 2)
                request = urllib.request.Request(ready["url"] + "/experimental/m2/command",
                                                 data=json_bytes({"id": "close", "op": "close"}),
                                                 headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(request, timeout=5) as response:
                    self.assertEqual(response.status, 200)
                    self.assertTrue(json.loads(response.read())["ok"])
                physical.wait(timeout=10)
        finally:
            if rejected and rejected.poll() is None:
                rejected.kill()
                rejected.wait(timeout=10)
            if physical and physical.poll() is None:
                physical.kill()
                physical.wait(timeout=10)
            if rejected and rejected.stderr:
                rejected.stderr.close()
            if physical and physical.stdin:
                physical.stdin.close()
            if out:
                out.close()
            if err:
                err.close()
            provider.close()

    def test_logical_shutdown_claim_consumed_by_physical_off_is_not_resurrected(self):
        c = self.new_client("logical-off-abandonment", recovery="managed")
        c.create("logical-off")
        gate = c.provider.gate()
        c.provider.add()
        c.prompt("logical-off", "root", "abandon logical claim cross-policy")
        request, response = c.provider.received.get(timeout=10)
        self.assertEqual(request["model"], "m3b-public-test")
        self.assertIs(response, gate)
        running = c.history("logical-off")["lastExecution"]
        self.assertEqual((running["status"], running["steps"], running["physicalAttempts"]), ("running", 1, 1))
        c.close_for_reopen()
        gate.release()
        self.assertTrue(gate.done.wait(timeout=5))

        c.restart_profile("physical", "off")
        abandoned = c.history("logical-off")["lastExecution"]
        self.assertEqual((abandoned["status"], abandoned["reason"], abandoned["steps"], abandoned["physicalAttempts"]),
                         ("interrupted", "shutdown", 1, 1))
        self.assertEqual(len(c.provider.requests), 1)
        c.close_for_reopen()

        c.restart_profile("physical", "managed")
        persisted = c.history("logical-off")["lastExecution"]
        self.assertEqual((persisted["status"], persisted["reason"], persisted["steps"], persisted["physicalAttempts"]),
                         ("interrupted", "shutdown", 1, 1))
        self.assertEqual(len(c.provider.requests), 1)


if __name__ == "__main__":
    unittest.main()
