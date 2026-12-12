"""Pinned public SDK reference stimulus for NI05 unreadable project discovery."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import os
from pathlib import Path
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time
import tempfile
import unittest


BASELINE = Path("/home/btnt51/ai/opencode/rust/target/v2-baseline")
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"))
FIXTURE = Path(__file__).parent / "fixtures/native-instructions/baseline_unreadable.ts"
FIXTURE_DIR = Path(__file__).parent / "fixtures/native-instructions"
OBSERVER_SOURCE = FIXTURE_DIR / "observer/index.ts"
REFERENCE_CONTROL = FIXTURE_DIR / "reference_sdk_control.ts"
REFERENCE_BOUNDARIES = FIXTURE_DIR / "reference_boundaries.ts"
NATIVE_BIN = Path(os.environ.get("OPENCODE_RUST_BIN", ""))
LEGACY_BIN = Path(os.environ.get("OPENCODE_NI_LEGACY_BIN", ""))
BRIDGE_HOST = Path(os.environ.get("OPENCODE_BRIDGE_HOST", ""))


def sanitized_lines(value):
    prefixes = ("error:", "Error:", "SETUP_", "TypeError:", "TimeoutError:", "ECONN")
    return [line[:500] for line in value.splitlines() if line.startswith(prefixes)][:8]


def public_event_name(event):
    return event.get("type") or event.get("event") or ""


def event_session(event):
    if event.get("sessionID") is not None:
        return event["sessionID"]
    data = event.get("data")
    return data.get("sessionID") if isinstance(data, dict) else None


def public_event_data(event):
    return event.get("data") if isinstance(event.get("data"), dict) else event


def instruction_updates(events):
    return [event for event in events if public_event_name(event).endswith("instructions.updated")]


def jsonl_hash(value):
    return isinstance(value, str) and len(value) == 64 and all(character in "0123456789abcdef" for character in value)


def public_canonical_json(value):
    if isinstance(value, dict):
        keys = sorted(value, key=lambda key: key.encode("utf-16-be", "surrogatepass"))
        return "{" + ",".join(f"{json.dumps(key, ensure_ascii=False)}:{public_canonical_json(value[key])}" for key in keys) + "}"
    if isinstance(value, list):
        return "[" + ",".join(public_canonical_json(item) for item in value) + "]"
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def public_hash(value):
    return hashlib.sha256(public_canonical_json(value).encode("utf-8")).hexdigest()


def responses_system_contents(body):
    for message in body.get("input", []):
        if not isinstance(message, dict) or message.get("role") not in {"developer", "system"}:
            continue
        content = message.get("content")
        if isinstance(content, str):
            yield content
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    yield part["text"]


def chat_message_contents(body, role):
    for message in body.get("messages", []):
        if not isinstance(message, dict) or message.get("role") != role:
            continue
        content = message.get("content")
        if isinstance(content, str):
            yield content
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    yield part["text"]


def instruction_update_wrapper(text):
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"<system-update>\n{escaped}\n</system-update>"


def public_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from public_strings(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from public_strings(key)
            yield from public_strings(item)


def has_public_pair(value, field, expected):
    if isinstance(value, dict):
        return value.get(field) == expected or any(has_public_pair(item, field, expected) for item in value.values())
    if isinstance(value, list):
        return any(has_public_pair(item, field, expected) for item in value)
    return False


def public_field_values(value, field):
    if isinstance(value, dict):
        if field in value:
            yield value[field]
        for item in value.values():
            yield from public_field_values(item, field)
    elif isinstance(value, list):
        for item in value:
            yield from public_field_values(item, field)


def dedupe_durable_events(events):
    seen = set()
    result = []
    for event in events:
        durable = event.get("durable")
        if isinstance(durable, dict):
            identity = (durable.get("aggregateID"), durable.get("seq"))
            if identity in seen:
                continue
            seen.add(identity)
        result.append(event)
    return result


def response_stream(identifier):
    events = [
        {"type": "response.output_item.added", "output_index": 0, "item": {"type": "message", "id": "out_1", "role": "assistant", "content": []}},
        {"type": "response.output_text.delta", "output_index": 0, "content_index": 0, "item_id": "out_1", "delta": "fixture answer"},
        {"type": "response.output_item.done", "output_index": 0, "item": {"type": "message", "id": "out_1", "role": "assistant", "content": [{"type": "output_text", "text": "fixture answer"}]}},
        {"type": "response.completed", "response": {"id": identifier, "status": "completed", "output": [{"type": "message", "id": "out_1", "role": "assistant", "content": [{"type": "output_text", "text": "fixture answer"}]}], "usage": {"input_tokens": 20, "output_tokens": 4, "total_tokens": 24}}},
    ]
    return "".join(f"data: {json.dumps(event, separators=(',', ':'))}\n\n" for event in events).encode()


class PublicGateProvider:
    def __init__(self, observer_path, mode="normal"):
        self.observer_path = Path(observer_path)
        self.mode = mode
        self.requests = []
        self.condition = threading.Condition()
        self.release_gate = threading.Event()
        self.used_hooks = set()
        self.primary_count = 0
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("content-length", "0"))).decode("utf-8")
                full_url = f"http://{self.headers.get('host')}{self.path}"
                kind, session_id, hook_index = parent._correlate("POST", full_url, raw)
                with parent.condition:
                    item = {"occurrence": len(parent.requests) + 1, "method": "POST", "url": full_url, "body": raw, "kind": kind, "sessionID": session_id, "hookOccurrence": hook_index}
                    parent.requests.append(item)
                    if kind == "primary":
                        parent.primary_count += 1
                        primary_index = parent.primary_count
                    else:
                        primary_index = 0
                    parent.condition.notify_all()
                gate_this = kind == "primary" and parent.mode in {"retry", "crash"} and primary_index == 1
                if gate_this:
                    parent.release_gate.wait(75)
                if parent.mode == "retry" and gate_this:
                    status = 503
                    body = json.dumps({"error": {"message": "fixture server busy", "type": "server_error"}}).encode()
                    response_headers = {"content-type": "application/json", "x-should-retry": "true"}
                else:
                    status = 200
                    body = response_stream(f"resp_{item['occurrence']}")
                    response_headers = {"content-type": "text/event-stream"}
                self.send_response(status)
                for key, value in response_headers.items():
                    self.send_header(key, value)
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *_args):
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def _correlate(self, method, url, body):
        if not self.observer_path.exists():
            return None, None, None
        try:
            lines = self.observer_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return None, None, None
        with self.condition:
            for index, line in enumerate(lines):
                if index in self.used_hooks:
                    continue
                try:
                    observation = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if observation.get("hook") != "http.request":
                    continue
                if observation.get("method") == method and observation.get("url") == url and observation.get("body") == body:
                    self.used_hooks.add(index)
                    return observation.get("kind"), observation.get("sessionID"), index + 1
        return None, None, None

    def wait_primary(self, number=1, timeout=75):
        deadline = time.monotonic() + timeout
        with self.condition:
            while self.primary_count < number:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"public provider did not observe primary request {number}")
                self.condition.wait(remaining)
        with self.condition:
            return [item for item in self.requests if item["kind"] == "primary"][number - 1]

    def close(self):
        self.release_gate.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


class ReferenceSDKControl:
    def __init__(self, provider, root, database_name, reuse=False):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.project = self.root / "project"
        self.project.mkdir(parents=True, exist_ok=True)
        (self.project / ".git").mkdir(exist_ok=True)
        self.config = self.root / "config"
        self.config.mkdir(parents=True, exist_ok=True)
        self.home = self.root / "home"
        self.home.mkdir(parents=True, exist_ok=True)
        self.database = self.root / database_name
        self.observer = self.root / "observer"
        self.observer.mkdir(exist_ok=True)
        if not reuse:
            shutil.copyfile(OBSERVER_SOURCE, self.observer / "index.ts")
        self.observations = self.root / "observations.jsonl"
        self.env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.root / "xdg"),
            "OPENCODE_TEST_HOME": str(self.home),
            "OPENCODE_NI_SDK_ENTRY": str(BASELINE / "packages/sdk/src/index.ts"),
            "OPENCODE_NI_PROJECT": str(self.project),
            "OPENCODE_NI_CONFIG": str(self.config),
            "OPENCODE_NI_DATABASE": str(self.database),
            "OPENCODE_NI_OBSERVER_DIR": str(self.observer),
            "OPENCODE_NI_OBSERVATIONS": str(self.observations),
            "OPENCODE_NI_LOOPBACK": provider.base_url,
        }
        Path(self.env["XDG_CONFIG_HOME"]).mkdir(exist_ok=True)
        self.process = subprocess.Popen(
            [str(BUN), "--no-env-file", str(REFERENCE_CONTROL)],
            cwd=BASELINE,
            env=self.env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self.lines = queue.Queue()
        self.stdout_diagnostics = []
        self.public_closed = False
        self.killed = False
        self.stdout_thread = threading.Thread(target=self._read_stdout, daemon=True)
        self.stderr_lines = []
        self.stdout_thread.start()
        self.stderr_thread = threading.Thread(target=self._read_stderr, daemon=True)
        self.stderr_thread.start()
        try:
            deadline = time.monotonic() + 75
            while True:
                ready = self._next_line(max(0.1, deadline - time.monotonic()))
                if ready.get("control_ready"):
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError("public SDK child did not report readiness")
            self.serial = 0
        except BaseException:
            self.kill()
            raise

    def _read_stdout(self):
        for line in self.process.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def _read_stderr(self):
        for line in self.process.stderr:
            sanitized = sanitized_lines(line)
            self.stderr_lines.extend(sanitized)

    def _next_line(self, timeout):
        deadline = time.monotonic() + timeout
        while True:
            line = self.lines.get(timeout=max(0.01, deadline - time.monotonic()))
            if line is None:
                raise RuntimeError("public SDK child exited before reply")
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                self.stdout_diagnostics.extend(sanitized_lines(line))
                if time.monotonic() >= deadline:
                    raise TimeoutError("public SDK child emitted no public control reply")

    def command(self, op, **fields):
        self.serial += 1
        request_id = self.serial
        self.process.stdin.write(json.dumps({"id": request_id, "op": op, **fields}, ensure_ascii=True) + "\n")
        self.process.stdin.flush()
        while True:
            item = self._next_line(75)
            if item.get("control_reply") != request_id:
                continue
            if "error" in item:
                raise AssertionError(f"public SDK operation {op} failed: {item['error']}")
            return item.get("result")

    def kill(self):
        if self.process.poll() is None:
            self.process.kill()
            self.killed = True
        self.process.wait(timeout=10)
        self.stdout_thread.join(timeout=5)
        self.stderr_thread.join(timeout=5)

    def close(self):
        failure = None
        if self.process.poll() is None:
            try:
                self.command("close")
                self.public_closed = True
                self.process.stdin.close()
                self.process.wait(timeout=30)
            except BaseException as cause:
                failure = cause
                try:
                    self.process.stdin.close()
                except BaseException:
                    pass
                if self.process.poll() is None:
                    self.kill()
        if self.process.poll() is None:
            self.process.wait(timeout=30)
        self.stdout_thread.join(timeout=5)
        self.stderr_thread.join(timeout=5)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if not stream.closed:
                stream.close()
        if failure is not None:
            raise failure


def chat_stream(text="fixture answer"):
    events = [
        {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
    ]
    return ("".join(f"data: {json.dumps(event, separators=(',', ':'))}\n\n" for event in events) + "data: [DONE]\n\n").encode()


def echo_stream(text="echo fixture"):
    call = {"index": 0, "id": "call_ni_fixture", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": text}, separators=(",", ":"))}}
    events = [
        {"choices": [{"index": 0, "delta": {"tool_calls": [call]}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
    ]
    return ("".join(f"data: {json.dumps(event, separators=(',', ':'))}\n\n" for event in events) + "data: [DONE]\n\n").encode()


class NativeGateProvider:
    def __init__(self, mode="normal"):
        self.mode = mode
        self.requests = []
        self.condition = threading.Condition()
        self.release_gate = threading.Event()
        self.server = None
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("content-length", "0"))).decode("utf-8")
                with parent.condition:
                    item = {"occurrence": len(parent.requests) + 1, "method": "POST", "url": f"http://{self.headers.get('host')}{self.path}", "body": raw}
                    parent.requests.append(item)
                    parent.condition.notify_all()
                occurrence = item["occurrence"]
                if parent.mode in {"retry", "crash"} and occurrence == 1:
                    parent.release_gate.wait(75)
                if parent.mode in {"retry", "echo-retry"} and occurrence == 1:
                    status = 503
                    body = json.dumps({"error": {"message": "fixture server busy", "type": "server_error"}}).encode()
                    response_headers = {"content-type": "application/json", "x-should-retry": "true"}
                else:
                    status = 200
                    body = echo_stream() if (parent.mode == "echo" and occurrence == 1) or (parent.mode == "echo-retry" and occurrence == 2) else chat_stream()
                    response_headers = {"content-type": "text/event-stream"}
                try:
                    self.send_response(status)
                    for key, value in response_headers.items():
                        self.send_header(key, value)
                    self.send_header("content-length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *_args):
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def wait_request(self, number=1, timeout=75):
        deadline = time.monotonic() + timeout
        with self.condition:
            while len(self.requests) < number:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"native provider did not observe request {number}")
                self.condition.wait(remaining)
            return self.requests[number - 1]

    def close(self):
        self.release_gate.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


class NativeAgent:
    def __init__(self, provider, root, db_name="native.db", instructions="v2", tool_policy="none", reuse=False, directory=None, instruction_config=None, test_home=None, project=None, binary=None, legacy=False, host=None, tmpdir=None):
        self.binary = Path(binary) if binary is not None else NATIVE_BIN
        selected_host = Path(host) if host is not None else BRIDGE_HOST
        if not self.binary.is_absolute() or not self.binary.is_file():
            raise RuntimeError("setup failure: selected public Rust agent binary is unavailable")
        if not BUN.is_absolute() or not BUN.is_file() or not selected_host.is_absolute() or not selected_host.is_file():
            raise RuntimeError("setup failure: supplied Bun or bridge host path is unavailable")
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.project = Path(project) if project is not None else self.root / "project"
        self.project.mkdir(exist_ok=True)
        (self.project / ".git").mkdir(exist_ok=True)
        self.directory = Path(directory) if directory is not None else self.project
        self.config = Path(instruction_config) if instruction_config is not None else self.root / "instruction-config"
        self.config.mkdir(exist_ok=True)
        self.home = Path(test_home) if test_home is not None else self.root / "home"
        self.home.mkdir(exist_ok=True)
        self.xdg = self.root / "xdg"
        self.xdg.mkdir(exist_ok=True)
        self.database = self.root / db_name
        self.env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.xdg),
            "OPENCODE_TEST_HOME": str(self.home),
        }
        if tmpdir is not None:
            self.env["TMPDIR"] = str(tmpdir)
        command = [str(self.binary), "agent", "--db", str(self.database), "--directory", str(self.directory), "--base-url", provider.base_url, "--model", "fixture-model", "--bun", str(BUN), "--host", str(selected_host), "--timeout-ms", "60000", "--tool-policy", tool_policy, "--max-steps", "4", "--step-accounting", "logical"]
        if not legacy:
            command.extend(["--instructions", instructions])
            if instructions == "v2":
                command.extend(["--instruction-config", str(self.config)])
        command.extend(["--restart-recovery", "managed"])
        self.command_args = command
        self.process = subprocess.Popen(command, cwd=self.directory, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.items = queue.Queue()
        self.events = []
        self.replies = {}
        self.condition = threading.Condition()
        self.stdout_thread = threading.Thread(target=self._read_stdout, daemon=True)
        self.stderr_lines = []
        self.stderr_thread = threading.Thread(target=self._read_stderr, daemon=True)
        self.cleanup_errors = []
        self.stdout_thread.start()
        self.stderr_thread.start()
        try:
            self.wait_event("ready", timeout=75)
            self.serial = 0
        except BaseException:
            self.kill()
            raise

    @staticmethod
    def _event_name(item):
        return item.get("event") or item.get("type")

    @staticmethod
    def _session(item):
        return item.get("sessionID") or item.get("data", {}).get("sessionID")

    def _read_stdout(self):
        for line in self.process.stdout:
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                self.items.put({"_diagnostic": sanitized_lines(line)})
                continue
            with self.condition:
                if item.get("ok") is not None and "id" in item:
                    self.replies[item["id"]] = item
                else:
                    self.events.append(item)
                self.condition.notify_all()
        with self.condition:
            self.condition.notify_all()

    def _read_stderr(self):
        for line in self.process.stderr:
            self.stderr_lines.extend(sanitized_lines(line))

    def wait_event(self, name, predicate=lambda _item: True, timeout=75, after=0):
        deadline = time.monotonic() + timeout
        with self.condition:
            while True:
                for index, item in enumerate(self.events[after:], start=after):
                    if self._event_name(item) == name and predicate(item):
                        return index, item
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"native event {name} was not observed")
                self.condition.wait(remaining)

    def command(self, op, **fields):
        self.serial += 1
        request_id = self.serial
        self.process.stdin.write(json.dumps({"id": request_id, "op": op, **fields}, ensure_ascii=True) + "\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + 75
        with self.condition:
            while request_id not in self.replies:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"native command {op} did not reply")
                self.condition.wait(remaining)
            reply = self.replies.pop(request_id)
        return reply

    def raw_command(self, frame, request_id, timeout=75):
        self.process.stdin.write(frame + "\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + timeout
        with self.condition:
            while request_id not in self.replies:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("native raw JSONL command did not reply")
                self.condition.wait(remaining)
            return self.replies.pop(request_id)

    def close(self):
        errors = []
        if self.process.poll() is None:
            try:
                reply = self.command("close")
                if not reply.get("ok"):
                    errors.append({"operation": "close", "reply": reply})
            except BaseException as cause:
                errors.append({"operation": "close", "type": type(cause).__name__, "message": str(cause)})
            finally:
                if not self.process.stdin.closed:
                    try:
                        self.process.stdin.close()
                    except BaseException as cause:
                        errors.append({"operation": "stdin.close", "type": type(cause).__name__, "message": str(cause)})
        if self.process.poll() is None:
            try:
                self.process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                errors.append({"operation": "wait", "message": "public close did not stop the process within 30 seconds"})
                self.kill()
        self.stdout_thread.join(timeout=5)
        self.stderr_thread.join(timeout=5)
        if self.stdout_thread.is_alive() or self.stderr_thread.is_alive():
            errors.append({"operation": "readers", "message": "stdout/stderr reader did not stop"})
        if self.process.returncode not in (0, None):
            errors.append({"operation": "exit", "returncode": self.process.returncode})
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if not stream.closed:
                try:
                    stream.close()
                except BaseException as cause:
                    errors.append({"operation": "stream.close", "type": type(cause).__name__, "message": str(cause)})
        self.cleanup_errors = errors
        if errors:
            artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", "/tmp"))
            try:
                (artifacts / f"native-cleanup-{self.database.name}.json").write_text(json.dumps({"pid": self.process.pid, "returncode": self.process.poll(), "errors": errors}, indent=2) + "\n", encoding="utf-8")
            except OSError:
                pass
            if sys.exc_info()[0] is None:
                raise AssertionError(json.dumps(errors))

    def kill(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait(timeout=10)
        self.stdout_thread.join(timeout=5)
        self.stderr_thread.join(timeout=5)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if not stream.closed:
                stream.close()


class BaselineUnreadableInstructions(unittest.TestCase):
    def test_pinned_reference_blob_rendering_and_retry_preparation(self):
        if os.getuid() != 1000:
            self.fail("setup failure: pinned reference profile requires ordinary uid 1000")
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        with tempfile.TemporaryDirectory(prefix="ni-reference-boundaries-") as scratch:
            owned = Path(scratch)
            for name in ("home", "xdg", "project", "config", "state"):
                (owned / name).mkdir(parents=True)
            (owned / "project" / ".git").mkdir()
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "LANG": os.environ.get("LANG", "C.UTF-8"),
                "HOME": str(owned / "home"),
                "XDG_CONFIG_HOME": str(owned / "xdg"),
                "OPENCODE_TEST_HOME": str(owned / "home"),
                "OPENCODE_NI_ARTIFACTS": str(artifacts),
                "OPENCODE_NI_REF_PROJECT": str(owned / "project"),
                "OPENCODE_NI_REF_CONFIG": str(owned / "config"),
                "OPENCODE_NI_REF_DATABASE": str(owned / "state" / "reference.db"),
                "OPENCODE_NI_SDK_ENTRY": str(BASELINE / "packages/sdk/src/index.ts"),
            }
            result = subprocess.run(
                [str(BUN), "--no-env-file", str(FIXTURE_DIR / "reference_boundaries.ts")],
                cwd=BASELINE,
                env=env,
                check=False,
                capture_output=True,
                text=True,
                timeout=300,
            )
            diagnostics = artifacts / "reference-boundaries-v14-runner-failure.json"
            if result.returncode != 0:
                diagnostics.write_text(json.dumps({"exit_code": result.returncode, "stdout": sanitized_lines(result.stdout), "stderr": sanitized_lines(result.stderr)}, indent=2) + "\n", encoding="utf-8")
            self.assertEqual(result.returncode, 0, f"pinned public boundary fixture failed; see {diagnostics}")
            report = json.loads((artifacts / "reference-boundaries-v14-r2.json").read_text(encoding="utf-8"))
            self.assertTrue(report["cleanup"]["sdkClosed"])
            self.assertTrue(report["cleanup"]["providerStopped"])
            requests = report["provider"]["requests"]
            self.assertTrue(requests)
            self.assertTrue(all(item["kind"] in {"primary", "title", "compaction", "generate"} and item["hookOccurrence"] is not None for item in requests))

            def primary(session_id):
                values = report["identities"][session_id]
                matches = [item for item in values if item["kind"] == "primary"]
                return matches

            first = primary("first_stored_primary")
            later = primary("later_equivalent_primary")
            same = primary("same_observation_primary")
            unicode_primary = primary("unicode_primary")
            retry = primary("retry_primary")
            self.assertEqual(len(first), 1)
            self.assertEqual(len(later), 1)
            self.assertEqual(len(same), 1)
            self.assertEqual(len(unicode_primary), 1)
            self.assertEqual(len(retry), 2)
            retry_wire = [item for item in requests if item["kind"] == "primary" and item["sessionID"] == "ses_ni_retry_reference"]
            self.assertEqual(len(retry_wire), 2)

            first_entries = report["observations"]["first_stored"]["entries"]
            later_entries = report["observations"]["later_equivalent"]["entries"]
            same_entries = report["observations"]["same_observation"]["entries"]
            self.assertEqual(next(item["value"] for item in first_entries if item["key"] == "a"), {"z": 1, "a": 2})
            self.assertEqual(next(item["value"] for item in later_entries if item["key"] == "b"), {"a": 2, "z": 1})
            self.assertEqual(next(item["value"] for item in same_entries if item["key"] == "aa"), {"north": 1, "south": 2})
            self.assertEqual(next(item["value"] for item in same_entries if item["key"] == "bb"), {"south": 2, "north": 1})
            self.assertEqual(list(next(item["value"] for item in first_entries if item["key"] == "a")), ["z", "a"])
            self.assertEqual(list(next(item["value"] for item in later_entries if item["key"] == "b")), ["a", "z"])
            self.assertEqual(list(next(item["value"] for item in same_entries if item["key"] == "aa")), ["north", "south"])
            self.assertEqual(list(next(item["value"] for item in same_entries if item["key"] == "bb")), ["south", "north"])
            first_numeric = next(item["value"] for item in first_entries if item["key"] == "numeric")
            self.assertEqual(list(first_numeric), ["2", "10", "A"])

            first_update = instruction_updates(report["observations"]["first_stored"]["events"])
            later_update = instruction_updates(report["observations"]["later_equivalent"]["events"])
            same_update = instruction_updates(report["observations"]["same_observation"]["events"])
            self.assertEqual(len(first_update), 1)
            self.assertEqual(len(later_update), 1)
            self.assertEqual(len(same_update), 1)
            first_delta = public_event_data(first_update[0])["delta"]
            later_delta = public_event_data(later_update[0])["delta"]
            same_delta = public_event_data(same_update[0])["delta"]
            self.assertTrue(jsonl_hash(first_delta["api/a"]))
            self.assertEqual(first_delta["api/a"], later_delta["api/b"])
            self.assertEqual(same_delta["api/aa"], same_delta["api/bb"])

            unicode_entries = report["observations"]["unicode"]["entries"]
            self.assertEqual(next(item["value"] for item in unicode_entries if item["key"] == "lone"), "left-\ud800-right")
            self.assertEqual(next(item["value"] for item in unicode_entries if item["key"] == "literal"), "\\ud800")
            self.assertEqual(next(item["value"] for item in unicode_entries if item["key"] == "pair"), "😀")
            self.assertEqual(next(item["value"] for item in unicode_entries if item["key"] == "object"), {"escaped": "\\ud800"})
            unicode_context = [item for item in report["provider"]["context_events"] if item.get("event", {}).get("sessionID") == report["observations"]["unicode"]["sessionID"]]
            context_strings = list(public_strings(unicode_context))
            self.assertTrue(any("left-\ud800-right" in value for value in context_strings))
            self.assertTrue(any('<context key="literal">\n\\ud800\n</context>' in value for value in context_strings))
            self.assertTrue(any("😀" in value for value in context_strings))
            self.assertTrue(any('"escaped": "\\\\ud800"' in value for value in context_strings))
            unicode_wire = json.loads(unicode_primary[0]["body"])
            wire_strings = list(public_strings(unicode_wire))
            wire_text = "\n".join(wire_strings)
            self.assertIn("left-\ufffd-right", wire_text)
            self.assertNotIn("left-\ud800-right", wire_text)
            self.assertIn("😀", wire_text)
            self.assertIn("\\ud800", wire_text)
            self.assertIn('"escaped": "\\\\ud800"', wire_text)

            for request in requests:
                hook = report["provider"]["http_requests"][request["hookOccurrence"] - 1]
                self.assertEqual((request["method"], request["url"], request["body"], request["kind"]), (hook["method"], hook["url"], hook["body"], hook["kind"]))
            first_wire = json.loads(first[0]["body"])
            later_wire = json.loads(later[0]["body"])
            same_wire = json.loads(same[0]["body"])
            retry_first = json.loads(retry_wire[0]["body"])
            retry_second = json.loads(retry_wire[1]["body"])
            self.assertLess(first_wire["instructions"].index('"z": 1'), first_wire["instructions"].index('"a": 2'))
            self.assertLess(later_wire["instructions"].index('"z": 1'), later_wire["instructions"].index('"a": 2'))
            self.assertLess(first_wire["instructions"].index('"2": "two"'), first_wire["instructions"].index('"10": "ten"'))
            self.assertLess(same_wire["instructions"].index('"south": 2'), same_wire["instructions"].index('"north": 1'))
            same_instruction_text = same_wire["instructions"]
            for key in ("aa", "bb"):
                start = same_instruction_text.index(f'<context key="{key}">')
                end = same_instruction_text.index("</context>", start)
                self.assertLess(same_instruction_text.index('"south": 2', start, end), same_instruction_text.index('"north": 1', start, end))
            self.assertIn('"north": 1', json.dumps(report["observations"]["same_observation"]["entries"], ensure_ascii=False))
            self.assertIn('"south": 2', json.dumps(report["observations"]["same_observation"]["entries"], ensure_ascii=False))
            baseline_block = '<context key="retry">\nbefore\n</context>'
            self.assertIn(baseline_block, retry_first["instructions"])
            self.assertIn(baseline_block, retry_second["instructions"])
            update_block = 'The context under "retry" changed and supersedes the previous value:\n<context key="retry">\n\ufffd\n</context>'
            retry_system_messages = list(responses_system_contents(retry_second))
            self.assertEqual(retry_system_messages.count(update_block), 1)
            retry_wire_text = "\n".join(public_strings(retry_second))
            self.assertIn("\ufffd", retry_wire_text)
            self.assertNotIn("\ud800", retry_wire_text)

            events_before = report["observations"]["before_retry_events"]
            events_after = report["observations"]["after_retry_events"]
            retry_session_id = "ses_ni_retry_reference"
            before_session_events = [event for event in dedupe_durable_events(events_before) if event_session(event) == retry_session_id]
            after_session_events = [event for event in dedupe_durable_events(events_after) if event_session(event) == retry_session_id]
            self.assertEqual(len(instruction_updates(before_session_events)), 1)
            updates = instruction_updates(after_session_events)
            self.assertEqual(len(updates), 2)
            update_data = public_event_data(updates[-1])
            self.assertIn("api/retry", update_data["delta"])
            self.assertTrue(jsonl_hash(update_data["delta"]["api/retry"]))
            self.assertEqual(update_data.get("text"), 'The context under "retry" changed and supersedes the previous value:\n<context key="retry">\n\ud800\n</context>')
            self.assertEqual(next(item["value"] for item in report["observations"]["retry_entries"] if item["key"] == "retry"), "\ud800")
            start_events_after = [event for event in after_session_events if public_event_name(event).endswith("session.step.started")]
            self.assertEqual(len(start_events_after), 2)
            assistant_ids = [value for value in public_field_values(start_events_after[0], "assistantMessageID") if isinstance(value, str)]
            self.assertEqual(len(assistant_ids), 1)
            assistant_id = assistant_ids[0]
            self.assertNotEqual(assistant_id, "msg_ni_retry_reference")
            self.assertTrue(all(assistant_id in public_field_values(event, "assistantMessageID") for event in start_events_after))
            ended_events = [event for event in after_session_events if public_event_name(event).endswith("session.step.ended")]
            self.assertEqual(len(ended_events), 1)
            self.assertIn(assistant_id, public_field_values(ended_events[0], "assistantMessageID"))
            successful = [event for event in after_session_events if public_event_name(event).endswith("session.execution.succeeded")]
            self.assertTrue(successful)
            retry_durable = [event for event in after_session_events if public_event_name(event).endswith("retry.scheduled")]
            self.assertTrue(retry_durable)
            retry_data = public_event_data(retry_durable[-1])
            self.assertEqual(retry_data.get("sessionID"), retry_session_id)
            self.assertEqual(retry_data.get("assistantMessageID"), assistant_id)
            self.assertEqual(retry_data.get("attempt"), 2)
            self.assertIsInstance(retry_data.get("at"), int)
            self.assertIsInstance(retry_data.get("error"), dict)
            self.assertTrue(has_public_pair(retry_data["error"], "status", 503))

            primary_model = next(item for item in report["provider"]["model_requests"] if item["sessionID"] == retry_session_id and item["kind"] == "primary")
            retry_models = [item for item in report["provider"]["model_requests"] if item["sessionID"] == retry_session_id and item["kind"] == "primary"]
            self.assertEqual(len(retry_models), 2)
            retry_hook_records = [item for item in report["provider"]["retry_events"] if has_public_pair(item.get("event", {}), "sessionID", retry_session_id) and has_public_pair(item.get("event", {}), "attempt", 2) and has_public_pair(item.get("event", {}), "agent", primary_model["agent"]) and has_public_pair(item.get("event", {}), "model", primary_model["model"])]
            self.assertEqual(len(retry_hook_records), 1)
            retry_hook = retry_hook_records[0]
            hook_error = next((value for value in public_field_values(retry_hook["event"], "error") if isinstance(value, dict)), None)
            self.assertIsInstance(hook_error, dict)
            self.assertTrue(has_public_pair(hook_error, "status", 503))
            self.assertGreater(retry_hook["order"], retry_wire[0]["order"])
            self.assertLess(retry_hook["order"], retry_wire[1]["order"])

            step_start_seq = [next(value["seq"] for value in public_field_values(event, "durable") if isinstance(value, dict)) for event in start_events_after]
            update_seq = next(value["seq"] for value in public_field_values(updates[-1], "durable") if isinstance(value, dict))
            retry_seq = next(value["seq"] for value in public_field_values(retry_durable[-1], "durable") if isinstance(value, dict))
            ended_seq = next(value["seq"] for value in public_field_values(ended_events[0], "durable") if isinstance(value, dict))
            self.assertLess(step_start_seq[0], retry_seq)
            self.assertLess(retry_seq, update_seq)
            self.assertLess(update_seq, step_start_seq[1])
            self.assertLess(step_start_seq[1], ended_seq)
            success_seq = next(value["seq"] for value in public_field_values(successful[-1], "durable") if isinstance(value, dict))
            self.assertLess(ended_seq, success_seq)

            admission = [event for event in after_session_events if public_event_name(event).endswith("session.inbox.enqueued")]
            delivery = [event for event in after_session_events if public_event_name(event).endswith("session.inbox.delivered")]
            self.assertEqual(len(admission), 1)
            self.assertEqual(len(delivery), 1)
            enqueued_data = public_event_data(admission[0])
            delivered_data = public_event_data(delivery[0])
            self.assertEqual(enqueued_data.get("inboxID"), "msg_ni_retry_reference")
            self.assertEqual(enqueued_data.get("item", {}).get("type"), "user")
            self.assertEqual(enqueued_data.get("item", {}).get("payload", {}).get("text"), "reference retry root")
            self.assertEqual(enqueued_data.get("item", {}).get("delivery"), "steer")
            self.assertEqual(delivered_data, {"sessionID": retry_session_id, "inboxID": "msg_ni_retry_reference"})
            retry_context = report["observations"]["retry_context"]
            original_users = [message for message in retry_context if message.get("type") == "user" and message.get("id") == "msg_ni_retry_reference"]
            self.assertEqual(len(original_users), 1)
            self.assertEqual(original_users[0].get("text"), "reference retry root")

            self.assertTrue(any("\ud800" in value for value in public_strings(update_data.get("text", ""))))
            actual_update_block = 'The context under "retry" changed and supersedes the previous value:\n<context key="retry">\n\ud800\n</context>'
            self.assertEqual(sum(value.count(actual_update_block) for value in public_strings(report["observations"]["retry_context"])), 1)
            retry_context_events = [item["event"] for item in report["provider"]["context_events"] if item.get("event", {}).get("sessionID") == retry_session_id]
            self.assertEqual(sum(value.count(actual_update_block) for value in public_strings(retry_context_events)), 1)

    def test_pinned_reference_managed_restart_refresh(self):
        if os.getuid() != 1000:
            self.fail("setup failure: pinned reference profile requires ordinary uid 1000")
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        with tempfile.TemporaryDirectory(prefix="ni-reference-restart-") as scratch:
            root = Path(scratch) / "profile"
            root.mkdir()
            observation_path = root / "observations.jsonl"
            provider = PublicGateProvider(observation_path, mode="crash")
            session_id = "ses_ni_restart_reference"
            clients = []
            primary_failure = None
            cleanup_errors = []
            report = {"baseline_commit": "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", "sessionID": session_id}
            try:
                first = ReferenceSDKControl(provider, root, "reference.db")
                clients.append(first)
                first.command("session.create", sessionID=session_id)
                first.command("entry.put", sessionID=session_id, key="restart", value="before")
                first.command("prompt", sessionID=session_id, itemID="msg_ni_restart_reference", text="reference restart root")
                first_wire = provider.wait_primary(1)
                report["first_wire"] = first_wire
                self.assertIn("before", json.loads(first_wire["body"])["instructions"])
                log_before = first.command("log", sessionID=session_id)
                report["events_before"] = log_before
                first.command("entry.put", sessionID=session_id, key="restart", value="wide-\ud800-tail")
                log_after_put = first.command("log", sessionID=session_id)
                report["events_after_put"] = log_after_put
                before_updates = instruction_updates(log_before)
                after_updates = instruction_updates(log_after_put)
                self.assertEqual(before_updates, after_updates)
                first.kill()
                report["intentional_sigkill"] = {"pid": first.process.pid, "returncode": first.process.returncode, "stopped": first.process.poll() is not None}
                self.assertEqual(first.process.returncode, -signal.SIGKILL)
                provider.release_gate.set()
                second = ReferenceSDKControl(provider, root, "reference.db", reuse=True)
                clients.append(second)
                provider.wait_primary(2)
                second.command("wait", sessionID=session_id)
                final_events = second.command("log", sessionID=session_id)
                messages = second.command("messages", sessionID=session_id)
                inbox = second.command("inbox", sessionID=session_id)
                durable_events = dedupe_durable_events(final_events)
                updates = instruction_updates(durable_events)
                report.update({"events_after_recovery": final_events, "messages": messages, "inbox": inbox})
                self.assertEqual(len(updates), 2)
                notice = [event for event in durable_events if public_event_name(event).endswith("session.synthetic")]
                notice = [event for event in notice if any(isinstance(metadata, dict) and metadata.get("notice") == "restart" for metadata in public_field_values(event, "metadata"))]
                self.assertEqual(len(notice), 1)
                restart_description = "Continuing after restart"
                restart_text = "The server restarted while you were working. Continue from where you left off without repeating completed work."
                self.assertTrue(any(restart_description == value for value in public_strings(notice[0])))
                self.assertTrue(any(restart_text == value for value in public_strings(notice[0])))
                execution_started = [event for event in durable_events if public_event_name(event).endswith("session.execution.started")]
                execution_succeeded = [event for event in durable_events if public_event_name(event).endswith("session.execution.succeeded")]
                self.assertTrue(execution_started)
                self.assertTrue(execution_succeeded)
                notice_seq = next(value.get("seq") for value in public_field_values(notice[0], "durable") if isinstance(value, dict))
                start_seq = next(value.get("seq") for value in public_field_values(execution_started[-1], "durable") if isinstance(value, dict))
                update_seq = next(value.get("seq") for value in public_field_values(updates[-1], "durable") if isinstance(value, dict))
                success_seq = next(value.get("seq") for value in public_field_values(execution_succeeded[-1], "durable") if isinstance(value, dict))
                self.assertLess(notice_seq, start_seq)
                self.assertLess(start_seq, update_seq)
                self.assertLess(update_seq, success_seq)
                recovered_wire = provider.wait_primary(2)
                recovered_body = json.loads(recovered_wire["body"])
                self.assertIn("before", recovered_body["instructions"])
                recovered_context = second.command("context", sessionID=session_id)
                report["context"] = recovered_context
                wire_strings = list(public_strings(recovered_body))
                self.assertTrue(any("wide-\ufffd-tail" in value for value in wire_strings))
                self.assertFalse(any("\ud800" in value for value in wire_strings))
                self.assertTrue(any("wide-\ud800-tail" in value for value in public_strings(recovered_context)))
                self.assertTrue(any("wide-\ud800-tail" in value for value in public_strings(public_event_data(updates[-1]).get("text", ""))))
                recovered_wire_text = "\n".join(public_strings(recovered_body))
                self.assertIn("changed and supersedes", recovered_wire_text)
                self.assertIn("wide-\ufffd-tail", recovered_wire_text)
                self.assertFalse(any("\ud800" in value for value in public_strings(recovered_body)))
                context_notice = [item for item in recovered_context if item.get("type") == "synthetic" and any(isinstance(metadata, dict) and metadata.get("notice") == "restart" for metadata in public_field_values(item, "metadata"))]
                self.assertEqual(len(context_notice), 1)
                self.assertTrue(any(restart_text == value for value in public_strings(context_notice[0])))
                self.assertEqual(sum(1 for event in durable_events if public_event_name(event).endswith("session.inbox.enqueued")), 1)
                self.assertEqual(sum(1 for event in durable_events if public_event_name(event).endswith("session.inbox.delivered")), 1)
                for request in provider.requests:
                    hook = json.loads(observation_path.read_text(encoding="utf-8").splitlines()[request["hookOccurrence"] - 1])
                    self.assertEqual((request["method"], request["url"], request["body"], request["kind"]), (hook["method"], hook["url"], hook["body"], hook["kind"]))
                original_messages = [item for item in messages["data"] if item.get("id") == "msg_ni_restart_reference"]
                self.assertEqual(len(original_messages), 1)
                self.assertEqual(list(public_strings(original_messages[0])).count("reference restart root"), 1)
                self.assertNotIn("msg_ni_restart_reference", json.dumps(inbox, ensure_ascii=True))
                report.update({"events_before": log_before, "events_after_put": log_after_put, "events_after_recovery": final_events, "messages": messages, "context": recovered_context, "inbox": inbox, "provider_requests": provider.requests})
            except BaseException as cause:
                primary_failure = cause
                report["primary_failure"] = {"type": type(cause).__name__, "message": str(cause)}
            finally:
                process_results = []
                for client in clients:
                    try:
                        client.close()
                    except BaseException as cause:
                        cleanup_errors.append({"pid": client.process.pid, "type": type(cause).__name__, "message": str(cause)})
                        if client.process.poll() is None:
                            try:
                                client.kill()
                            except BaseException as kill_cause:
                                cleanup_errors.append({"pid": client.process.pid, "type": type(kill_cause).__name__, "message": str(kill_cause)})
                    if client.process.poll() is None:
                        try:
                            client.kill()
                        except BaseException as kill_cause:
                            cleanup_errors.append({"pid": client.process.pid, "type": type(kill_cause).__name__, "message": str(kill_cause)})
                    process_results.append({"pid": client.process.pid, "returncode": client.process.poll(), "stopped": client.process.poll() is not None, "public_sdk_closed": client.public_closed, "killed": client.killed})
                try:
                    provider.close()
                except BaseException as cause:
                    cleanup_errors.append({"resource": "provider", "type": type(cause).__name__, "message": str(cause)})
                report["provider_requests"] = provider.requests
                report["observer"] = observation_path.read_text(encoding="utf-8").splitlines() if observation_path.exists() else []
                report["cleanup"] = {"processes": process_results, "all_processes_stopped": bool(process_results) and all(item["stopped"] for item in process_results), "errors": cleanup_errors, "provider_stopped": not provider.thread.is_alive()}
                try:
                    (artifacts / "reference-restart-v14-r2.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
                except BaseException as cause:
                    cleanup_errors.append({"resource": "report", "type": type(cause).__name__, "message": str(cause)})
            if primary_failure is not None:
                raise primary_failure
            self.assertFalse(cleanup_errors, json.dumps(cleanup_errors))
            self.assertTrue(report["cleanup"]["all_processes_stopped"])
            self.assertTrue(report["cleanup"]["provider_stopped"])
    def test_pinned_public_json_boundary_matrix(self):
        if os.getuid() != 1000:
            self.fail("setup failure: pinned reference profile requires ordinary uid 1000")
        artifact_dir = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        server_entry = Path(os.environ.get("OPENCODE_NI_SERVER_ENTRY", ""))
        if not artifact_dir.is_absolute() or not artifact_dir.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        if not server_entry.is_absolute() or not server_entry.is_file():
            self.fail("setup failure: OPENCODE_NI_SERVER_ENTRY must name the supplied public export file")
        if not BASELINE.is_dir() or not BUN.is_file():
            self.fail("setup failure: pinned baseline or Bun executable is unavailable")

        report_path = artifact_dir / "json-boundary-observations.json"
        diagnostics_path = artifact_dir / "json-boundary-runner-failure.json"
        with tempfile.TemporaryDirectory(prefix="ni-json-baseline-") as scratch:
            owned = Path(scratch)
            roots = {
                "home": owned / "home",
                "xdg": owned / "xdg",
                "project": owned / "project-http",
                "config": owned / "config-http",
                "database": owned / "state-http" / "reference.db",
                "sdk_project": owned / "project-sdk",
                "sdk_config": owned / "config-sdk",
                "sdk_database": owned / "state-sdk" / "reference.db",
            }
            for path in (roots["home"], roots["xdg"], roots["project"], roots["config"], roots["sdk_project"], roots["sdk_config"], roots["database"].parent, roots["sdk_database"].parent):
                path.mkdir(parents=True, exist_ok=True)
            for path in (roots["project"], roots["sdk_project"]):
                (path / ".git").mkdir()

            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "LANG": os.environ.get("LANG", "C.UTF-8"),
                "HOME": str(roots["home"]),
                "XDG_CONFIG_HOME": str(roots["xdg"]),
                "OPENCODE_TEST_HOME": str(roots["home"]),
                "OPENCODE_NI_ARTIFACTS": str(artifact_dir),
                "OPENCODE_NI_SERVER_ENTRY": str(server_entry),
                "OPENCODE_NI_SDK_ENTRY": str(BASELINE / "packages/sdk/src/index.ts"),
                "OPENCODE_NI_JSON_PROJECT": str(roots["project"]),
                "OPENCODE_NI_JSON_CONFIG": str(roots["config"]),
                "OPENCODE_NI_JSON_DATABASE": str(roots["database"]),
                "OPENCODE_NI_JSON_SDK_PROJECT": str(roots["sdk_project"]),
                "OPENCODE_NI_JSON_SDK_CONFIG": str(roots["sdk_config"]),
                "OPENCODE_NI_JSON_SDK_DATABASE": str(roots["sdk_database"]),
            }
            result = subprocess.run(
                [str(BUN), "--no-env-file", str(Path(__file__).parent / "fixtures/native-instructions/json_boundary_baseline.ts")],
                cwd=BASELINE,
                env=env,
                check=False,
                capture_output=True,
                text=True,
                timeout=300,
            )
            if result.returncode != 0:
                diagnostics_path.write_text(
                    json.dumps({"exit_code": result.returncode, "stdout": sanitized_lines(result.stdout), "stderr": sanitized_lines(result.stderr)}, indent=2) + "\n",
                    encoding="utf-8",
                )
            self.assertEqual(result.returncode, 0, f"pinned public JSON fixture failed; see {diagnostics_path}")
            report = json.loads(report_path.read_text(encoding="utf-8"))
            actual = next(item["response"] for item in report["operations"] if item["id"] == "public-json-summary")
            operation = lambda suffix: next(item for item in report["operations"] if item["kind"] == "http" and item["request"]["url"].endswith(suffix))
            self.assertTrue(report["cleanup"]["sdk_closed"])
            self.assertTrue(report["cleanup"]["server_scope_closed"])
            self.assertTrue(all(status == 204 for status in actual["valid_statuses"].values()))
            self.assertEqual(actual["invalid_statuses"], {"nonfinite-overflow": 400, "infinity-token": 400, "malformed-json": 400})
            self.assertEqual(actual["bytes262144_status"], 204)
            self.assertEqual(actual["bytes262145_status"], 413)
            self.assertEqual(actual["normalized_byte_lengths"], {"accepted_limit": 262144, "lone_surrogate": 8, "emoji": 6, "rejected_limit": 262145})
            self.assertEqual(operation("/json.precision-rounding")["request"]["body"], '{"value":9007199254740993}')
            self.assertEqual(operation("/json.nonfinite-overflow")["request"]["body"], '{"value":1e400}')
            self.assertEqual(operation("/json.infinity-token")["request"]["body"], '{"value":Infinity}')
            self.assertEqual(operation("/json.malformed-json")["request"]["body"], '{"value":')
            self.assertEqual(len(operation("/json.bytes262144")["request"]["body"].encode("utf-8")), 262154)
            self.assertEqual(actual["negative_zero_value"], 0)
            self.assertEqual(actual["precision_value"], 9007199254740992)
            self.assertEqual(actual["lone_high_value"], "\ud800")
            self.assertEqual(actual["lone_low_value"], "\udfff")
            self.assertEqual(actual["paired_surrogate_value"], "😀")
            self.assertEqual(actual["lone_surrogate_key_value"], {"\ud800": "kept"})
            self.assertEqual(actual["emoji_value"], "😀")
            self.assertTrue(actual["rejected_keys_absent"])
            self.assertIsNone(actual["sdk_infinity_value"])
            self.assertIsNone(actual["sdk_nan_value"])

    def test_native_entry_storage_and_off_retention(self):
        with tempfile.TemporaryDirectory(prefix="ni-native-entries-") as scratch:
            provider = NativeGateProvider()
            agent = NativeAgent(provider, scratch)
            session_id = "ses_native_entries"
            second_id = "ses_native_entries_other"
            operations = []
            try:
                operations.append(agent.command("session.create", sessionID=session_id))
                operations.append(agent.command("session.create", sessionID=second_id))
                cases = [
                    ("a.null", None),
                    ("b.boolean", True),
                    ("c.string", "text"),
                    ("d.array", [None, False, "x", {"b": 2, "a": 1}]),
                    ("e.object", {"z": 1, "a": 2}),
                ]
                for key, value in cases:
                    operations.append(agent.command("session.instructions.entry.put", sessionID=session_id, key=key, value=value))
                operations.append(agent.command("session.instructions.entry.put", sessionID=session_id, key="e.object", value={"a": 9}))
                operations.append(agent.command("session.instructions.entry.put", sessionID=second_id, key="e.object", value={"separate": True}))
                operations.append(agent.command("session.instructions.entry.remove", sessionID=session_id, key="absent"))
                operations.append(agent.command("session.instructions.entry.remove", sessionID=session_id, key="b.boolean"))
                operations.append(agent.command("session.instructions.entry.put", sessionID=session_id, key="b.boolean", value=False))
                maximum = "a" * 262142
                over = "b" * 262143
                operations.append(agent.command("session.instructions.entry.put", sessionID=session_id, key="bytes.max", value=maximum))
                oversized = agent.command("session.instructions.entry.put", sessionID=session_id, key="bytes.over", value=over)
                operations.append(oversized)
                invalid_key = agent.command("session.instructions.entry.put", sessionID=session_id, key="Bad Key", value="no")
                unknown_session = agent.command("session.instructions.entry.list", sessionID="ses_unknown")
                listed = agent.command("session.instructions.entry.list", sessionID=session_id)
                other = agent.command("session.instructions.entry.list", sessionID=second_id)
                operations.extend([invalid_key, unknown_session, listed, other])
                self.assertTrue(all(item["ok"] for item in operations if item is not oversized and item is not invalid_key and item is not unknown_session))
                self.assertFalse(oversized["ok"])
                self.assertEqual(oversized["error"]["code"], "LIMIT_EXCEEDED")
                self.assertFalse(invalid_key["ok"])
                self.assertEqual(invalid_key["error"]["code"], "INVALID_REQUEST")
                self.assertFalse(unknown_session["ok"])
                self.assertEqual(unknown_session["error"]["code"], "NOT_FOUND")
                values = listed["result"]
                self.assertEqual([item["key"] for item in values], sorted(item["key"] for item in values))
                self.assertEqual(next(item["value"] for item in values if item["key"] == "e.object"), {"a": 9})
                self.assertEqual(len(next(item["value"] for item in values if item["key"] == "bytes.max")), 262142)
                self.assertNotIn("bytes.over", [item["key"] for item in values])
                self.assertEqual(other["result"], [{"key": "e.object", "value": {"separate": True}}])
                self.assertTrue(agent.close() is None)

                off = NativeAgent(provider, scratch, instructions="off", reuse=True)
                off_result = off.command("session.instructions.entry.list", sessionID=session_id)
                self.assertFalse(off_result["ok"])
                self.assertEqual(off_result["error"]["code"], "INVALID_REQUEST")
                off.close()

                reopened = NativeAgent(provider, scratch, reuse=True)
                persisted = reopened.command("session.instructions.entry.list", sessionID=session_id)
                self.assertTrue(persisted["ok"])
                self.assertEqual(persisted["result"], values)
                report = {"operations": operations, "invalid_key": invalid_key, "unknown_session": unknown_session, "off_result": off_result, "reopened_entries": persisted["result"], "provider_requests": provider.requests}
                artifact = Path(os.environ["OPENCODE_NI_ARTIFACTS"]) / "native-entry-storage.json"
                artifact.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
                reopened.close()
            finally:
                try:
                    if agent.process.poll() is None:
                        agent.close()
                finally:
                    provider.close()

    def test_native_activation_cli_and_default_profile(self):
        if not NATIVE_BIN.is_absolute() or not NATIVE_BIN.is_file():
            self.fail("setup failure: OPENCODE_RUST_BIN must name the supplied immutable candidate")
        if not BUN.is_file() or not BRIDGE_HOST.is_file():
            self.fail("setup failure: Bun or bridge host path is unavailable")
        with tempfile.TemporaryDirectory(prefix="ni-native-cli-") as scratch:
            root = Path(scratch)
            project = root / "project"
            project.mkdir()
            config = root / "instruction-config"
            config.mkdir()
            home = root / "home"
            home.mkdir()
            xdg = root / "xdg"
            xdg.mkdir()
            common = [str(NATIVE_BIN), "agent", "--db", str(root / "invalid.db"), "--directory", str(project), "--base-url", "http://127.0.0.1:1/v1", "--model", "fixture-model", "--bun", str(BUN), "--host", str(BRIDGE_HOST), "--timeout-ms", "60000", "--tool-policy", "none", "--max-steps", "4"]
            env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": os.environ.get("LANG", "C.UTF-8"), "HOME": str(home), "XDG_CONFIG_HOME": str(xdg), "OPENCODE_TEST_HOME": str(home)}
            invalid = [
                ("missing-logical", ["--instructions", "v2", "--instruction-config", str(config)]),
                ("off-with-config", ["--step-accounting", "logical", "--instructions", "off", "--instruction-config", str(config)]),
                ("relative-config", ["--step-accounting", "logical", "--instructions", "v2", "--instruction-config", "relative-config"]),
                ("duplicate-mode", ["--step-accounting", "logical", "--instructions", "v2", "--instructions", "off"]),
                ("unknown-flag", ["--step-accounting", "logical", "--not-a-public-flag"]),
            ]
            results = {}
            for name, arguments in invalid:
                result = subprocess.run(common + arguments, cwd=root, env=env, check=False, capture_output=True, text=True, timeout=30)
                results[name] = {"returncode": result.returncode, "stdout": result.stdout, "stderr": sanitized_lines(result.stderr)}
                self.assertEqual(result.returncode, 2, name)
                self.assertNotIn('"event":"ready"', result.stdout, name)

            def launch_valid(label, extra):
                process = subprocess.Popen(common[:3] + [str(root / f"{label}.db")] + common[4:] + extra, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
                try:
                    line = process.stdout.readline()
                    ready = json.loads(line)
                    self.assertEqual(ready, {"event": "ready", "protocol": "m2a/2"})
                    process.stdin.write('{"id":1,"op":"close"}\n')
                    process.stdin.flush()
                    reply = json.loads(process.stdout.readline())
                    self.assertTrue(reply["ok"])
                    process.stdin.close()
                    process.wait(timeout=30)
                    stderr = sanitized_lines(process.stderr.read())
                    return {"ready": ready, "close": reply, "exit_code": process.returncode, "stderr": stderr}
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=10)
                    for stream in (process.stdin, process.stdout, process.stderr):
                        if not stream.closed:
                            stream.close()

            default_off = launch_valid("default-off", ["--step-accounting", "logical", "--restart-recovery", "managed"])
            default_v2 = launch_valid("default-v2", ["--step-accounting", "logical", "--instructions", "v2", "--restart-recovery", "managed"])
            expected_default = xdg / "opencode"
            self.assertTrue(expected_default.is_dir())
            results["default_off"] = default_off
            results["default_v2"] = default_v2
            (Path(os.environ["OPENCODE_NI_ARTIFACTS"]) / "native-activation-cli.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    def test_native_entry_removal_survives_restart_once(self):
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        with tempfile.TemporaryDirectory(prefix="ni-native-removal-restart-") as scratch:
            provider = NativeGateProvider()
            owners = []
            cleanup_errors = []
            primary_failure = None
            report = {"sessionID": "ses_native_removal_restart", "itemID": "msg_native_removal_restart", "phase": "started"}
            try:
                session_id = report["sessionID"]
                owner = NativeAgent(provider, scratch)
                owners.append(owner)
                self.assertTrue(owner.command("session.create", sessionID=session_id)["ok"])
                self.assertTrue(owner.command("session.instructions.entry.put", sessionID=session_id, key="reopen", value="initial value")["ok"])
                self.assertTrue(owner.command("session.prompt", sessionID=session_id, itemID=report["itemID"], text="initialize before removal")["ok"])
                report["first_request"] = provider.wait_request(1)
                self.assertTrue(owner.command("session.awaitIdle", sessionID=session_id)["ok"])
                first_history = owner.command("session.history", sessionID=session_id)["result"]
                first_events = [event for event in owner.events if event_session(event) == session_id]
                first_updates = instruction_updates(first_events)
                self.assertEqual(len(first_updates), 1)
                self.assertEqual(public_event_data(first_updates[0]).get("revision"), 1)
                report.update({"first_history": first_history, "first_events": first_events, "phase": "initial_observation_committed"})

                self.assertTrue(owner.command("session.instructions.entry.remove", sessionID=session_id, key="reopen")["ok"])
                report["entry_list_after_remove"] = owner.command("session.instructions.entry.list", sessionID=session_id)["result"]
                self.assertEqual(report["entry_list_after_remove"], [])
                self.assertEqual(len(instruction_updates([event for event in owner.events if event_session(event) == session_id])), 1)
                owner.close()
                report["first_owner_closed"] = owner.process.poll() == 0
                self.assertTrue(report["first_owner_closed"])

                owner = NativeAgent(provider, scratch, reuse=True)
                owners.append(owner)
                self.assertTrue(owner.command("session.instructions.entry.list", sessionID=session_id)["ok"])
                self.assertEqual(owner.command("session.instructions.entry.list", sessionID=session_id)["result"], [])
                self.assertTrue(owner.command("session.prompt", sessionID=session_id, itemID="msg_native_removal_after_restart", text="observe removal after restart")["ok"])
                report["second_request"] = provider.wait_request(2)
                self.assertTrue(owner.command("session.awaitIdle", sessionID=session_id)["ok"])
                second_history = owner.command("session.history", sessionID=session_id)["result"]
                second_events = [event for event in owner.events if event_session(event) == session_id]
                all_updates = instruction_updates(dedupe_durable_events([*first_events, *second_events]))
                self.assertEqual([public_event_data(event).get("revision") for event in all_updates], [1, 2])
                removal = public_event_data(all_updates[-1])
                removal_text = 'The context under "reopen" no longer applies. Disregard it.'
                self.assertEqual(removal["delta"], {"api/reopen": "removed"})
                self.assertEqual(removal.get("text"), removal_text)
                second_system = "\n".join(chat_message_contents({"messages": second_history["messages"]}, "system"))
                self.assertEqual(second_system.count(removal_text), 1)
                report.update({"second_history": second_history, "second_events": second_events, "phase": "removal_committed_after_restart"})
                owner.close()
                report["second_owner_closed"] = owner.process.poll() == 0
                self.assertTrue(report["second_owner_closed"])

                owner = NativeAgent(provider, scratch, reuse=True)
                owners.append(owner)
                self.assertTrue(owner.command("session.instructions.entry.list", sessionID=session_id)["ok"])
                self.assertEqual(owner.command("session.instructions.entry.list", sessionID=session_id)["result"], [])
                self.assertTrue(owner.command("session.prompt", sessionID=session_id, itemID="msg_native_removal_reopened_again", text="prepare after second reopen")["ok"])
                report["third_request"] = provider.wait_request(3)
                self.assertTrue(owner.command("session.awaitIdle", sessionID=session_id)["ok"])
                final_history = owner.command("session.history", sessionID=session_id)["result"]
                final_events = [event for event in owner.events if event_session(event) == session_id]
                final_updates = instruction_updates(dedupe_durable_events([*first_events, *second_events, *final_events]))
                self.assertEqual([public_event_data(event).get("revision") for event in final_updates], [1, 2])
                self.assertEqual(sum(1 for event in final_updates if public_event_data(event).get("text") == removal_text), 1)
                final_system = "\n".join(chat_message_contents({"messages": final_history["messages"]}, "system"))
                self.assertEqual(final_system.count(removal_text), 1)
                self.assertEqual(final_history["lastExecution"]["status"], "completed")
                self.assertEqual(len(provider.requests), 3)
                report.update({"final_history": final_history, "final_events": final_events, "phase": "removal_persisted_without_duplicate"})
            except BaseException as cause:
                primary_failure = cause
                report["failure"] = {"type": type(cause).__name__, "message": str(cause)}
            finally:
                for owner in owners:
                    if owner.process.poll() is None:
                        try:
                            owner.close()
                        except BaseException as cause:
                            cleanup_errors.append({"pid": owner.process.pid, "type": type(cause).__name__, "message": str(cause)})
                            if owner.process.poll() is None:
                                try:
                                    owner.kill()
                                except BaseException as kill_cause:
                                    cleanup_errors.append({"pid": owner.process.pid, "type": type(kill_cause).__name__, "message": str(kill_cause)})
                try:
                    provider.close()
                except BaseException as cause:
                    cleanup_errors.append({"resource": "provider", "type": type(cause).__name__, "message": str(cause)})
                report.update({"provider_requests": provider.requests, "owner_processes": [{"pid": owner.process.pid, "returncode": owner.process.poll(), "stopped": owner.process.poll() is not None} for owner in owners], "cleanup": {"provider_stopped": not provider.thread.is_alive(), "errors": cleanup_errors}})
                try:
                    (artifacts / "native-entry-removal-restart.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
                except BaseException as cause:
                    cleanup_errors.append({"resource": "report", "type": type(cause).__name__, "message": str(cause)})
            if primary_failure is not None:
                raise primary_failure
            self.assertFalse(cleanup_errors, json.dumps(cleanup_errors))
            self.assertTrue(report["cleanup"]["provider_stopped"])

    def test_native_blob_order_rendering_cases(self):
        with tempfile.TemporaryDirectory(prefix="ni-native-blobs-") as scratch:
            provider = NativeGateProvider()
            agent = NativeAgent(provider, scratch)
            requests = []
            sessions = {}
            try:
                profiles = [
                    ("ses_native_blob_first", [("a", {"z": 1, "a": 2}), ("numeric", {"10": "ten", "2": "two", "A": "upper"})]),
                    ("ses_native_blob_later", [("b", {"a": 2, "z": 1})]),
                    ("ses_native_blob_same", [("aa", {"north": 1, "south": 2}), ("bb", {"south": 2, "north": 1})]),
                ]
                for session_id, entries in profiles:
                    agent.command("session.create", sessionID=session_id)
                    for key, value in entries:
                        agent.command("session.instructions.entry.put", sessionID=session_id, key=key, value=value)
                    item_id = f"msg_{session_id}"
                    request_number = len(provider.requests) + 1
                    agent.command("session.prompt", sessionID=session_id, itemID=item_id, text=f"blob render {session_id}")
                    provider.wait_request(request_number)
                    agent.command("session.awaitIdle", sessionID=session_id)
                    sessions[session_id] = agent.command("session.instructions.entry.list", sessionID=session_id)["result"]
                requests = list(provider.requests)
                first_body, later_body, same_body = [json.loads(item["body"]) for item in requests]
                first_text = "\n".join(chat_message_contents(first_body, "system"))
                later_text = "\n".join(chat_message_contents(later_body, "system"))
                same_text = "\n".join(chat_message_contents(same_body, "system"))
                self.assertLess(first_text.index('"z": 1'), first_text.index('"a": 2'))
                self.assertLess(first_text.index('"2": "two"'), first_text.index('"10": "ten"'))
                self.assertLess(later_text.index('"z": 1'), later_text.index('"a": 2'))
                self.assertLess(same_text.index('"south": 2'), same_text.index('"north": 1'))
                for key in ("aa", "bb"):
                    start = same_text.index(f'<context key="{key}">')
                    end = same_text.index("</context>", start)
                    self.assertLess(same_text.index('"south": 2', start, end), same_text.index('"north": 1', start, end))
                self.assertEqual(sessions["ses_native_blob_later"][0]["value"], {"a": 2, "z": 1})
                self.assertEqual(sessions["ses_native_blob_same"], [{"key": "aa", "value": {"north": 1, "south": 2}}, {"key": "bb", "value": {"south": 2, "north": 1}}])
                first_entries = sessions["ses_native_blob_first"]
                self.assertEqual(list(next(item["value"] for item in first_entries if item["key"] == "a")), ["z", "a"])
                self.assertEqual(list(next(item["value"] for item in first_entries if item["key"] == "numeric")), ["2", "10", "A"])
                self.assertEqual(list(sessions["ses_native_blob_later"][0]["value"]), ["a", "z"])
                self.assertEqual(list(sessions["ses_native_blob_same"][0]["value"]), ["north", "south"])
                self.assertEqual(list(sessions["ses_native_blob_same"][1]["value"]), ["south", "north"])
                events = [event for event in agent.events if event_session(event) in {item[0] for item in profiles}]
                same_updates = instruction_updates([event for event in events if event_session(event) == "ses_native_blob_same"])
                self.assertEqual(len(same_updates), 1)
                delta = public_event_data(same_updates[0])["delta"]
                self.assertEqual(delta["api/aa"], delta["api/bb"])
                report = {"requests": requests, "events": events, "entries": sessions}
                (Path(os.environ["OPENCODE_NI_ARTIFACTS"]) / "native-blob-order.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
            finally:
                try:
                    agent.close()
                finally:
                    provider.close()

    def test_native_discovery_rendering_and_canonical_hashes(self):
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        with tempfile.TemporaryDirectory(prefix="ni-native-discovery-") as scratch:
            root = Path(scratch)
            project = root / "project"
            project.mkdir()
            subprocess.run(["git", "init", "--quiet", str(project)], cwd=root, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": os.environ.get("LANG", "C.UTF-8"), "HOME": str(root)}, check=True, timeout=30)
            nested = project / "nested"
            launch = nested / "leaf"
            launch.mkdir(parents=True)
            home = root / "home"
            home.mkdir()
            config = root / "instruction-config"
            config.mkdir()
            runtime_tmp = root / "tmp"
            (runtime_tmp / "opencode").mkdir(parents=True)
            xdg = root / "xdg"
            xdg.mkdir()
            global_file = config / "AGENTS.md"
            nearest_file = nested / "AGENTS.md"
            farther_file = project / "AGENTS.md"
            global_content = "GLOBAL-A\n"
            farther_lines = [f"line-{index:02d}-" + chr(ord("A") + index) * 80 for index in range(12)]
            farther_content = "\n".join(farther_lines) + "\n"
            global_file.write_text(global_content, encoding="utf-8")
            farther_file.write_text(farther_content, encoding="utf-8")

            numeric_value = {"10": "ten", "2": "two", "A": "upper", "\ue000": "bmp", "😀": "astral"}
            array_value = [1, "é", "e\u0301", {"z": 0, "a": 1}]
            numeric_canonical = '{"10":"ten","2":"two","A":"upper","😀":"astral","\ue000":"bmp"}'
            array_canonical = '[1,"é","e\u0301",{"a":1,"z":0}]'
            numeric_hash = hashlib.sha256(numeric_canonical.encode("utf-8")).hexdigest()
            array_hash = hashlib.sha256(array_canonical.encode("utf-8")).hexdigest()
            self.assertEqual(public_canonical_json(numeric_value), numeric_canonical)
            self.assertEqual(public_canonical_json(array_value), array_canonical)
            self.assertNotEqual(public_hash(["é"]), public_hash(["e\u0301"]))

            provider = NativeGateProvider()
            agent = NativeAgent(provider, root / "profile", directory=launch, instruction_config=config, test_home=home, project=project, tmpdir=runtime_tmp)
            session_id = "ses_native_discovery"
            report = {"sessionID": session_id, "source_paths": {"global": str(global_file.resolve()), "farther": str(farther_file.resolve()), "nearest": str(nearest_file.resolve())}}
            primary_failure = None
            cleanup_errors = []
            dedup_provider = None
            dedup_agent = None
            try:
                agent.command("session.create", sessionID=session_id)
                for key, value in (("hash.numeric", numeric_value), ("hash.array", array_value)):
                    self.assertTrue(agent.command("session.instructions.entry.put", sessionID=session_id, key=key, value=value)["ok"])

                def prepare(item_id, text, target_session=None):
                    target = target_session or session_id
                    number = len(provider.requests) + 1
                    self.assertTrue(agent.command("session.prompt", sessionID=target, itemID=item_id, text=text)["ok"])
                    request = provider.wait_request(number)
                    self.assertTrue(agent.command("session.awaitIdle", sessionID=target)["ok"])
                    return json.loads(request["body"])

                first_started = time.time()
                first_body = prepare("msg_ni04_initial", "NI04 initial source order")
                first_finished = time.time()
                system_first = "\n".join(chat_message_contents(first_body, "system"))
                expected_environment = "\n".join((
                    "Here is some useful information about the environment you are running in:",
                    "<env>",
                    f"  Working directory: {launch.resolve()}",
                    f"  Workspace root folder: {project.resolve()}",
                    "  Is directory a git repo: yes",
                    "  Platform: linux",
                    f"  Prefer {runtime_tmp / 'opencode'} over generic system temporary directories such as /tmp; it is pre-created and approved for external access.",
                    "</env>",
                ))
                date_candidates = {
                    f"Today's date: {time.strftime('%a %b %d %Y', time.localtime(instant))}"
                    for instant in (first_started, first_finished)
                }
                date_text = next((value for value in date_candidates if value in system_first), None)
                for line in expected_environment.splitlines():
                    self.assertIn(line, system_first)
                self.assertIsNotNone(date_text)
                global_block = f"Instructions from: {global_file.resolve()}\n{global_content}"
                farther_block = f"Instructions from: {farther_file.resolve()}\n{farther_content}"
                self.assertNotIn("Current conversation session ID:", system_first)
                self.assertLess(system_first.index(global_block), system_first.index(date_text))
                self.assertLess(system_first.index(global_block), system_first.index(farther_block))
                self.assertLess(system_first.index(farther_block), system_first.index(date_text))
                self.assertLess(system_first.index(date_text), system_first.index(expected_environment.splitlines()[0]))
                self.assertLess(system_first.index(global_block), system_first.index(farther_block))
                numeric_render = system_first[system_first.index('<context key="hash.numeric">'):system_first.index("</context>", system_first.index('<context key="hash.numeric">'))]
                self.assertLess(numeric_render.index('"2": "two"'), numeric_render.index('"10": "ten"'))
                self.assertLess(numeric_render.index('"\ue000": "bmp"'), numeric_render.index('"😀": "astral"'))

                sources = [{"path": str(global_file.resolve()), "content": global_content}, {"path": str(farther_file.resolve()), "content": farther_content}]
                updates = instruction_updates([event for event in agent.events if event_session(event) == session_id])
                self.assertEqual(len(updates), 1)
                initial = public_event_data(updates[0])
                self.assertEqual(initial.get("revision"), 1)
                self.assertNotIn("text", initial)
                self.assertEqual(initial["delta"]["api/hash.numeric"], numeric_hash)
                self.assertEqual(initial["delta"]["api/hash.array"], array_hash)
                self.assertEqual(initial["delta"]["core/instructions"], public_hash(sources))
                self.assertTrue(jsonl_hash(initial["delta"]["core/environment"]))
                self.assertTrue(jsonl_hash(initial["delta"]["core/date"]))

                nearest_content = "NEAR-A\n"
                nearest_file.write_text(nearest_content, encoding="utf-8")
                second_body = prepare("msg_ni04_add", "NI04 add nearest source")
                second_systems = list(chat_message_contents(second_body, "system"))
                system_second = "\n".join(second_systems)
                nearest_block = f"Instructions from: {nearest_file.resolve()}\n{nearest_content}"
                self.assertLess(system_second.index(global_block), system_second.index(farther_block))
                self.assertTrue(any(global_block in content and farther_block in content for content in second_systems))
                self.assertNotIn(nearest_block, system_second)
                add_update = instruction_updates([event for event in agent.events if event_session(event) == session_id])[-1]
                add_data = public_event_data(add_update)
                add_text = f"New instructions apply from:\n{nearest_block}"
                add_wrapper = instruction_update_wrapper(add_text)
                self.assertEqual(sum(content.count(add_wrapper) for content in chat_message_contents(second_body, "user")), 1)
                self.assertEqual(add_data.get("revision"), 2)
                self.assertEqual(add_data.get("text"), add_text)
                sources_three = [*sources[:1], {"path": str(nearest_file.resolve()), "content": nearest_content}, *sources[1:]]
                self.assertEqual(add_data["delta"]["core/instructions"], public_hash(sources_three))

                fresh_session = "ses_native_discovery_all_sources"
                self.assertTrue(agent.command("session.create", sessionID=fresh_session)["ok"])
                fresh_started = time.time()
                fresh_body = prepare("msg_ni04_fresh_three", "NI04 initial all source order", fresh_session)
                fresh_finished = time.time()
                fresh_system = "\n".join(chat_message_contents(fresh_body, "system"))
                fresh_events = [event for event in agent.events if event_session(event) == fresh_session]
                fresh_update = instruction_updates(fresh_events)[0]
                fresh_data = public_event_data(fresh_update)
                fresh_history = agent.command("session.history", sessionID=fresh_session)["result"]
                self.assertEqual(fresh_data.get("revision"), 1)
                self.assertNotIn("text", fresh_data)
                self.assertEqual(fresh_data["delta"]["core/instructions"], public_hash(sources_three))
                self.assertNotIn("Current conversation session ID:", fresh_system)
                self.assertLess(fresh_system.index(global_block), fresh_system.index(nearest_block))
                self.assertLess(fresh_system.index(nearest_block), fresh_system.index(farther_block))
                fresh_dates = {
                    f"Today's date: {time.strftime('%a %b %d %Y', time.localtime(instant))}"
                    for instant in (fresh_started, fresh_finished)
                }
                fresh_date = next((value for value in fresh_dates if value in fresh_system), None)
                self.assertIsNotNone(fresh_date)
                self.assertLess(fresh_system.index(farther_block), fresh_system.index(fresh_date))
                self.assertLess(fresh_system.index(fresh_date), fresh_system.index(expected_environment.splitlines()[0]))
                self.assertEqual(fresh_history["lastExecution"]["status"], "completed")
                fresh_users = [message for message in fresh_history["messages"] if message.get("itemID") == "msg_ni04_fresh_three" or message.get("id") == "msg_ni04_fresh_three"]
                self.assertEqual(len(fresh_users), 1)
                self.assertEqual(fresh_users[0].get("content"), "NI04 initial all source order")
                self.assertFalse(any(item.get("itemID") == "msg_ni04_fresh_three" for item in fresh_history["inbox"]))

                nearest_content = "NEAR-B\n"
                nearest_file.write_text(nearest_content, encoding="utf-8")
                replacement_body = prepare("msg_ni04_replace", "NI04 small replacement")
                replacement_update = instruction_updates([event for event in agent.events if event_session(event) == session_id])[-1]
                replacement_data = public_event_data(replacement_update)
                replacement_text = f"The instructions changed:\nInstructions from: {nearest_file.resolve()}\n{nearest_content}"
                replacement_wrapper = instruction_update_wrapper(replacement_text)
                self.assertEqual(sum(content.count(replacement_wrapper) for content in chat_message_contents(replacement_body, "user")), 1)
                self.assertEqual(replacement_data.get("revision"), 3)
                self.assertEqual(replacement_data.get("text"), replacement_text)
                self.assertEqual(replacement_data["delta"]["core/instructions"], public_hash([sources[0], {"path": str(nearest_file.resolve()), "content": nearest_content}, sources[1]]))

                long_new_lines = list(farther_lines)
                long_new_lines[6] = "line-06-" + "Z" * 80
                long_new_content = "\n".join(long_new_lines) + "\n"
                farther_file.write_text(long_new_content, encoding="utf-8")
                diff_body = prepare("msg_ni04_diff", "NI04 long source compact diff")
                diff_update = instruction_updates([event for event in agent.events if event_session(event) == session_id])[-1]
                diff_data = public_event_data(diff_update)
                hunk_lines = ["@@ -4,7 +4,7 @@"] + [f" {farther_lines[index]}" for index in (3, 4, 5)] + [f"-{farther_lines[6]}", f"+{long_new_lines[6]}"] + [f" {farther_lines[index]}" for index in (7, 8, 9)]
                golden_hunk = "\n".join(hunk_lines)
                diff_text = f"The instructions from {farther_file.resolve()} changed. Here's the diff:\n```diff\n{golden_hunk}\n```"
                diff_wrapper = instruction_update_wrapper(diff_text)
                self.assertEqual(sum(content.count(diff_wrapper) for content in chat_message_contents(diff_body, "user")), 1)
                replacement_candidate = f"The instructions changed:\nInstructions from: {farther_file.resolve()}\n{long_new_content}"
                utf16_length = lambda value: len(value.encode("utf-16-le", "surrogatepass")) // 2
                self.assertEqual(diff_data.get("revision"), 4)
                self.assertEqual(diff_data.get("text"), diff_text)
                self.assertLess(utf16_length(diff_text), utf16_length(replacement_candidate))
                self.assertEqual(diff_data["delta"]["core/instructions"], public_hash([sources[0], {"path": str(nearest_file.resolve()), "content": nearest_content}, {"path": str(farther_file.resolve()), "content": long_new_content}]))

                nearest_file.unlink()
                remove_body = prepare("msg_ni04_remove", "NI04 remove nearest source")
                remove_update = instruction_updates([event for event in agent.events if event_session(event) == session_id])[-1]
                remove_data = public_event_data(remove_update)
                remove_text = f"The instructions from {nearest_file.resolve()} no longer apply."
                remove_wrapper = instruction_update_wrapper(remove_text)
                self.assertEqual(sum(content.count(remove_wrapper) for content in chat_message_contents(remove_body, "user")), 1)
                self.assertEqual(remove_data.get("revision"), 5)
                self.assertEqual(remove_data.get("text"), remove_text)
                self.assertEqual(remove_data["delta"]["core/instructions"], public_hash([sources[0], {"path": str(farther_file.resolve()), "content": long_new_content}]))
                self.assertEqual(len(instruction_updates([event for event in agent.events if event_session(event) == session_id])), 5)

                dedup_root = root / "home-stop-profile"
                dedup_project = dedup_root / "project"
                dedup_project.mkdir(parents=True)
                subprocess.run(["git", "init", "--quiet", str(dedup_project)], cwd=dedup_root, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": os.environ.get("LANG", "C.UTF-8"), "HOME": str(dedup_root)}, check=True, timeout=30)
                home_directory = dedup_project / "nested" / "home"
                launch_directory = home_directory / "child"
                launch_directory.mkdir(parents=True)
                (dedup_project / "AGENTS.md").write_text("PROJECT-ABOVE-HOME\n", encoding="utf-8")
                (home_directory / "AGENTS.md").write_text("HOME-GLOBAL\n", encoding="utf-8")
                launch_agents = launch_directory / "AGENTS.md"
                launch_agents.write_text("LAUNCH-NEAR\n", encoding="utf-8")
                dedup_provider = NativeGateProvider()
                dedup_agent = NativeAgent(dedup_provider, dedup_root / "agent", directory=launch_directory, instruction_config=home_directory, test_home=home_directory, project=dedup_project)
                dedup_session = "ses_native_home_stop"
                dedup_agent.command("session.create", sessionID=dedup_session)
                dedup_agent.command("session.prompt", sessionID=dedup_session, itemID="msg_ni04_home", text="NI04 home stopping and dedup")
                dedup_request = dedup_provider.wait_request(1)
                dedup_agent.command("session.awaitIdle", sessionID=dedup_session)
                dedup_system = "\n".join(chat_message_contents(json.loads(dedup_request["body"]), "system"))
                home_path = str((home_directory / "AGENTS.md").resolve())
                launch_path = str(launch_agents.resolve())
                project_path = str((dedup_project / "AGENTS.md").resolve())
                self.assertLess(dedup_system.index(f"Instructions from: {home_path}"), dedup_system.index(f"Instructions from: {launch_path}"))
                self.assertEqual(dedup_system.count(f"Instructions from: {home_path}"), 1)
                self.assertNotIn("PROJECT-ABOVE-HOME", dedup_system)
                dedup_update = instruction_updates([event for event in dedup_agent.events if event_session(event) == dedup_session])[0]
                dedup_sources = [{"path": home_path, "content": "HOME-GLOBAL\n"}, {"path": launch_path, "content": "LAUNCH-NEAR\n"}]
                self.assertEqual(public_event_data(dedup_update)["delta"]["core/instructions"], public_hash(dedup_sources))
                self.assertNotEqual(home_path, project_path)

                report.update({"hash_vectors": {"numeric": numeric_hash, "array": array_hash}, "sources": sources, "fresh_session": fresh_session, "fresh_request": fresh_body, "fresh_events": fresh_events, "fresh_history": fresh_history, "home_stop_session": dedup_session})
            except BaseException as cause:
                primary_failure = cause
                report["failure"] = {"type": type(cause).__name__, "message": str(cause)}
            finally:
                for owner in (dedup_agent, agent):
                    if owner is None:
                        continue
                    try:
                        owner.close()
                    except BaseException as cause:
                        cleanup_errors.append({"pid": owner.process.pid, "type": type(cause).__name__, "message": str(cause)})
                        if owner.process.poll() is None:
                            try:
                                owner.kill()
                            except BaseException as kill_cause:
                                cleanup_errors.append({"pid": owner.process.pid, "type": type(kill_cause).__name__, "message": str(kill_cause)})
                for service in (dedup_provider, provider):
                    if service is None:
                        continue
                    try:
                        service.close()
                    except BaseException as cause:
                        cleanup_errors.append({"resource": "provider", "type": type(cause).__name__, "message": str(cause)})
                report["requests"] = provider.requests
                report["events"] = [event for event in agent.events if event_session(event) == session_id]
                report["home_stop_requests"] = dedup_provider.requests if dedup_provider is not None else []
                report["home_stop_events"] = [event for event in dedup_agent.events if event_session(event) == "ses_native_home_stop"] if dedup_agent is not None else []
                report["source_contents"] = {str(path.resolve()): path.read_text(encoding="utf-8") if path.exists() else None for path in (global_file, nearest_file, farther_file)}
                report["cleanup"] = {"processes_stopped": all(owner is None or owner.process.poll() is not None for owner in (dedup_agent, agent)), "providers_stopped": all(service is None or not service.thread.is_alive() for service in (dedup_provider, provider)), "errors": cleanup_errors}
                try:
                    (artifacts / "native-discovery-render-hash.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
                except BaseException as cause:
                    cleanup_errors.append({"resource": "report", "type": type(cause).__name__, "message": str(cause)})
            if primary_failure is not None:
                raise primary_failure
            self.assertFalse(cleanup_errors, json.dumps(cleanup_errors))
            self.assertTrue(report["cleanup"]["processes_stopped"])
            self.assertTrue(report["cleanup"]["providers_stopped"])

    def test_native_unavailable_source_recovery_and_later_retention(self):
        if os.getuid() != 1000:
            self.fail("setup failure: unavailable-source stimulus requires ordinary uid 1000")
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        with tempfile.TemporaryDirectory(prefix="ni-native-unavailable-") as scratch:
            root = Path(scratch)
            project = root / "project"
            project.mkdir()
            subprocess.run(["git", "init", "--quiet", str(project)], cwd=root, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": os.environ.get("LANG", "C.UTF-8"), "HOME": str(root)}, check=True, timeout=30)
            config = root / "instruction-config"
            config.mkdir()
            agents = project / "AGENTS.md"
            initial_content = "PROJECT-AGENT-A\n"
            next_content = "PROJECT-AGENT-B\n"
            agents.write_text(initial_content, encoding="utf-8")
            os.chmod(agents, 0)
            provider = NativeGateProvider()
            agent = None
            permissions_restored = False
            primary_failure = None
            cleanup_errors = []
            report = {"sessionID": "ses_native_unavailable", "itemID": "msg_native_unavailable", "projectSource": str(agents.resolve())}
            eacces = __import__("errno").EACCES
            binary_path = NATIVE_BIN.resolve()
            self.assertEqual(sys.platform, "linux")
            self.assertEqual(os.geteuid(), 1000)
            self.assertTrue(binary_path.is_file(), "setup failure: OPENCODE_RUST_BIN must name the invoked binary")
            report["execution"] = {
                "platform": sys.platform,
                "uid": os.getuid(),
                "euid": os.geteuid(),
                "binary": str(binary_path),
                "binary_sha256": hashlib.sha256(binary_path.read_bytes()).hexdigest(),
            }
            try:
                try:
                    agents.read_text(encoding="utf-8")
                except OSError as cause:
                    denied = True
                    report["initial_denied_read_errno"] = cause.errno
                else:
                    denied = False
                    report["initial_denied_read_errno"] = None
                self.assertTrue(denied, "setup failure: ordinary read did not fail for owned mode-000 AGENTS.md")
                self.assertEqual(report["initial_denied_read_errno"], eacces)
                report["permission_denied_before_start"] = denied
                agent = NativeAgent(provider, root / "agent", directory=project, instruction_config=config, project=project)
                session_id = "ses_native_unavailable"
                item_id = "msg_native_unavailable"
                self.assertTrue(agent.command("session.create", sessionID=session_id)["ok"])
                admission = agent.command("session.prompt", sessionID=session_id, itemID=item_id, text="native unavailable root", resume=False)
                self.assertTrue(admission["ok"])
                report["admission_ack"] = admission
                blocked_resume = agent.command("session.resume", sessionID=session_id)
                report["blocked_resume"] = blocked_resume
                self.assertFalse(blocked_resume["ok"])
                self.assertEqual(blocked_resume["error"]["code"], "INSTRUCTIONS_UNAVAILABLE")
                blocked_history = agent.command("session.history", sessionID=session_id)["result"]
                report["blocked_history"] = blocked_history
                blocked_events = [event for event in agent.events if event_session(event) == session_id]
                report["blocked_events"] = blocked_events
                blocked = [event for event in blocked_events if public_event_name(event).endswith("instructions.blocked")]
                self.assertTrue(blocked)
                blocked_data = public_event_data(blocked[-1])
                self.assertEqual(blocked_data.get("sessionID"), session_id)
                self.assertIn("core/instructions", blocked_data.get("keys", []))
                self.assertEqual(instruction_updates(blocked_events), [])
                self.assertFalse(any(public_event_name(event).endswith("attempt.started") or public_event_name(event).endswith("session.step.started") for event in blocked_events))
                self.assertEqual(provider.requests, [])
                self.assertTrue(any(item.get("itemID") == item_id for item in blocked_history["inbox"]))
                self.assertFalse(any(message.get("itemID") == item_id or message.get("id") == item_id for message in blocked_history["messages"]))

                os.chmod(agents, 0o644)
                permissions_restored = True
                report["readback_a"] = agents.read_text(encoding="utf-8")
                self.assertEqual(report["readback_a"], initial_content)
                self.assertTrue(agent.command("session.resume", sessionID=session_id)["ok"])
                first_request = provider.wait_request(1)
                self.assertTrue(agent.command("session.awaitIdle", sessionID=session_id)["ok"])
                first_history = agent.command("session.history", sessionID=session_id)["result"]
                report["first_history"] = first_history
                first_events = [event for event in agent.events if event_session(event) == session_id]
                report["first_events"] = first_events
                report["first_request"] = first_request
                first_updates = instruction_updates(first_events)
                self.assertEqual(len(first_updates), 1)
                first_update = public_event_data(first_updates[0])
                self.assertEqual(first_update.get("revision"), 1)
                self.assertNotIn("text", first_update)
                self.assertIn(initial_content.strip(), "\n".join(public_strings(json.loads(first_request["body"]))))
                first_user = [message for message in first_history["messages"] if message.get("itemID") == item_id or message.get("id") == item_id]
                self.assertEqual(len(first_user), 1)
                self.assertEqual(first_user[0].get("content"), "native unavailable root")
                self.assertFalse(any(item.get("itemID") == item_id for item in first_history["inbox"]))

                os.chmod(agents, 0)
                permissions_restored = False
                try:
                    agents.read_text(encoding="utf-8")
                except OSError as cause:
                    later_denied = True
                    report["later_denied_read_errno"] = cause.errno
                else:
                    later_denied = False
                    report["later_denied_read_errno"] = None
                self.assertTrue(later_denied, "setup failure: ordinary read did not fail after initialization")
                self.assertEqual(report["later_denied_read_errno"], eacces)
                self.assertTrue(agent.command("session.instructions.entry.put", sessionID=session_id, key="independent", value="before")["ok"])
                self.assertTrue(agent.command("session.instructions.entry.put", sessionID=session_id, key="independent", value="after")["ok"])
                self.assertTrue(agent.command("session.prompt", sessionID=session_id, itemID="msg_native_retained", text="independent available change")["ok"])
                second_request = provider.wait_request(2)
                self.assertTrue(agent.command("session.awaitIdle", sessionID=session_id)["ok"])
                second_history = agent.command("session.history", sessionID=session_id)["result"]
                report["second_history"] = second_history
                second_events = [event for event in agent.events if event_session(event) == session_id]
                report["second_events"] = second_events
                report["second_request"] = second_request
                second_updates = instruction_updates(second_events)
                self.assertEqual(len(second_updates), 2)
                second_update = public_event_data(second_updates[-1])
                self.assertEqual(second_update.get("revision"), 2)
                self.assertEqual(set(second_update["delta"]), {"api/independent"})
                second_system = "\n".join(chat_message_contents(json.loads(second_request["body"]), "system"))
                self.assertIn(f"Instructions from: {agents.resolve()}\n{initial_content}", second_system)
                self.assertNotIn("<context key=\"independent\">\nafter\n</context>", second_system)
                independent_update = '<context key="independent">\nafter\n</context>'
                independent_wrapper = instruction_update_wrapper(independent_update)
                self.assertEqual(sum(content.count(independent_wrapper) for content in chat_message_contents(json.loads(second_request["body"]), "user")), 1)
                self.assertNotIn("PROJECT-AGENT-B", second_system)
                self.assertEqual(sum(1 for message in second_history["messages"] if message.get("itemID") == item_id or message.get("id") == item_id), 1)

                os.chmod(agents, 0o644)
                permissions_restored = True
                agents.write_text(next_content, encoding="utf-8")
                report["readback_b"] = agents.read_text(encoding="utf-8")
                self.assertEqual(report["readback_b"], next_content)
                self.assertTrue(agent.command("session.prompt", sessionID=session_id, itemID="msg_native_source_restored", text="restored source change")["ok"])
                third_request = provider.wait_request(3)
                self.assertTrue(agent.command("session.awaitIdle", sessionID=session_id)["ok"])
                final_history = agent.command("session.history", sessionID=session_id)["result"]
                report["final_history"] = final_history
                final_events = [event for event in agent.events if event_session(event) == session_id]
                report["final_events"] = final_events
                report["third_request"] = third_request
                final_updates = instruction_updates(final_events)
                self.assertEqual(len(final_updates), 3)
                third_update = public_event_data(final_updates[-1])
                self.assertEqual(third_update.get("revision"), 3)
                self.assertIn("core/instructions", third_update["delta"])
                self.assertEqual(third_update.get("text"), f"The instructions changed:\nInstructions from: {agents.resolve()}\n{next_content}")
                third_system = "\n".join(chat_message_contents(json.loads(third_request["body"]), "system"))
                self.assertIn(f"Instructions from: {agents.resolve()}\n{initial_content}", third_system)
                self.assertNotIn(next_content, third_system)
                third_wrapper = instruction_update_wrapper(f"The instructions changed:\nInstructions from: {agents.resolve()}\n{next_content}")
                self.assertEqual(sum(content.count(third_wrapper) for content in chat_message_contents(json.loads(third_request["body"]), "user")), 1)
                expected_users = {item_id: "native unavailable root", "msg_native_retained": "independent available change", "msg_native_source_restored": "restored source change"}
                for expected_id, expected_text in expected_users.items():
                    user_messages = [message for message in final_history["messages"] if message.get("itemID") == expected_id or message.get("id") == expected_id]
                    self.assertEqual(len(user_messages), 1)
                    self.assertEqual(user_messages[0].get("content"), expected_text)
                self.assertFalse(final_history["inbox"])
                self.assertEqual(len(provider.requests), 3)
                self.assertEqual(len([event for event in final_events if public_event_name(event).endswith("attempt.started")]), 3)
                self.assertTrue(permissions_restored)
            except BaseException as cause:
                primary_failure = cause
                report["failure"] = {"type": type(cause).__name__, "message": str(cause)}
            finally:
                if not permissions_restored:
                    try:
                        os.chmod(agents, 0o644)
                        permissions_restored = True
                    except BaseException as cause:
                        cleanup_errors.append({"resource": "AGENTS.md", "type": type(cause).__name__, "message": str(cause)})
                if agent is not None:
                    try:
                        agent.close()
                    except BaseException as cause:
                        cleanup_errors.append({"pid": agent.process.pid, "type": type(cause).__name__, "message": str(cause)})
                        if agent.process.poll() is None:
                            try:
                                agent.kill()
                            except BaseException as kill_cause:
                                cleanup_errors.append({"pid": agent.process.pid, "type": type(kill_cause).__name__, "message": str(kill_cause)})
                    try:
                        provider.close()
                    except BaseException as cause:
                        cleanup_errors.append({"resource": "provider", "type": type(cause).__name__, "message": str(cause)})
                else:
                    try:
                        provider.close()
                    except BaseException as cause:
                        cleanup_errors.append({"resource": "provider", "type": type(cause).__name__, "message": str(cause)})
                report["provider_requests"] = provider.requests
                report["permissions_restored"] = permissions_restored
                report["final_file_mode"] = oct(agents.stat().st_mode & 0o777) if agents.exists() else None
                report["cleanup"] = {"process_stopped": agent is None or agent.process.poll() is not None, "provider_stopped": not provider.thread.is_alive(), "permissions_restored": permissions_restored, "errors": cleanup_errors}
                try:
                    (artifacts / "native-unavailable-recovery.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
                except BaseException as cause:
                    cleanup_errors.append({"resource": "report", "type": type(cause).__name__, "message": str(cause)})
            if primary_failure is not None:
                raise primary_failure
            self.assertFalse(cleanup_errors, json.dumps(cleanup_errors))
            self.assertTrue(report["cleanup"]["process_stopped"])
            self.assertTrue(report["cleanup"]["provider_stopped"])
            self.assertTrue(report["cleanup"]["permissions_restored"])
            self.assertEqual(report["final_file_mode"], "0o644")

    def test_native_retry_refreshes_context_within_same_logical_step(self):
        with tempfile.TemporaryDirectory(prefix="ni-native-retry-") as scratch:
            provider = NativeGateProvider(mode="retry")
            agent = NativeAgent(provider, scratch)
            session_id = "ses_native_retry"
            item_id = "msg_native_retry"
            try:
                agent.command("session.create", sessionID=session_id)
                agent.command("session.instructions.entry.put", sessionID=session_id, key="retry", value="before")
                prompt = agent.command("session.prompt", sessionID=session_id, itemID=item_id, text="native retry root")
                self.assertTrue(prompt["ok"])
                first_request = provider.wait_request(1)
                attempt1_index, attempt1 = agent.wait_event("attempt.started", lambda event: event_session(event) == session_id)
                self.assertEqual((attempt1.get("itemID"), attempt1.get("step"), attempt1.get("attempt"), attempt1.get("physicalAttempt")), (item_id, 1, 1, 1))
                first_body = json.loads(first_request["body"])
                baseline_block = '<context key="retry">\nbefore\n</context>'
                first_system = list(chat_message_contents(first_body, "system"))
                self.assertEqual(sum(content.count(baseline_block) for content in first_system), 1)
                events_before = [event for event in agent.events if event_session(event) == session_id]
                put = agent.command("session.instructions.entry.put", sessionID=session_id, key="retry", value="wide-\ud800-tail")
                self.assertTrue(put["ok"])
                events_after_put = [event for event in agent.events if event_session(event) == session_id]
                self.assertEqual(instruction_updates(events_before), instruction_updates(events_after_put))
                provider.release_gate.set()
                second_request = provider.wait_request(2)
                attempt2_index, attempt2 = agent.wait_event("attempt.started", lambda event: event_session(event) == session_id and event.get("attempt") == 2, after=attempt1_index + 1)
                idle = agent.command("session.awaitIdle", sessionID=session_id)
                self.assertTrue(idle["ok"])
                history = agent.command("session.history", sessionID=session_id)["result"]
                entries = agent.command("session.instructions.entry.list", sessionID=session_id)["result"]
                events = [event for event in agent.events if event_session(event) == session_id]
                updates = instruction_updates(events)
                self.assertEqual((attempt2.get("itemID"), attempt2.get("step"), attempt2.get("attempt"), attempt2.get("physicalAttempt")), (item_id, 1, 2, 2))
                self.assertEqual(len(updates), 2)
                update = public_event_data(updates[-1])
                self.assertEqual(update["revision"], 2)
                self.assertIn("api/retry", update["delta"])
                self.assertTrue(update.get("text"))
                actual_update_block = 'The context under "retry" changed and supersedes the previous value:\n<context key="retry">\nwide-\ud800-tail\n</context>'
                wire_update_block = 'The context under "retry" changed and supersedes the previous value:\n<context key="retry">\nwide-\ufffd-tail\n</context>'
                self.assertEqual(update.get("text"), actual_update_block)
                self.assertEqual(next(entry["value"] for entry in entries if entry["key"] == "retry"), "wide-\ud800-tail")
                retry_events = [event for event in events if public_event_name(event).endswith("retry.scheduled")]
                self.assertTrue(retry_events)
                second_body = json.loads(second_request["body"])
                second_system = list(chat_message_contents(second_body, "system"))
                self.assertEqual(sum(content.count(baseline_block) for content in second_system), 1)
                self.assertNotIn(wire_update_block, "\n".join(second_system))
                wire_update_wrapper = instruction_update_wrapper(wire_update_block)
                self.assertEqual(sum(content.count(wire_update_wrapper) for content in chat_message_contents(second_body, "user")), 1)
                wire_text = "\n".join(public_strings(second_body))
                self.assertIn("wide-\ufffd-tail", wire_text)
                self.assertNotIn("wide-\ud800-tail", wire_text)
                history_system = list(chat_message_contents({"messages": history["messages"]}, "system"))
                self.assertEqual(sum(content.count(actual_update_block) for content in history_system), 1)
                self.assertEqual(public_event_data(retry_events[0]).get("itemID"), item_id)
                self.assertEqual(public_event_data(retry_events[0]).get("attempt"), 2)
                self.assertEqual(history["lastExecution"]["steps"], 1)
                self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
                self.assertEqual(sum(1 for message in history["messages"] if message.get("itemID") == item_id or message.get("id") == item_id), 1)
                self.assertFalse(any(item.get("itemID") == item_id for item in history["inbox"]))
                report = {"first_request": first_request, "second_request": second_request, "events_before": events_before, "events_after_put": events_after_put, "events": events, "history": history, "provider_requests": provider.requests, "process_stderr": agent.stderr_lines}
                (Path(os.environ["OPENCODE_NI_ARTIFACTS"]) / "native-retry-boundary.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
            finally:
                try:
                    agent.close()
                finally:
                    provider.close()

    def test_native_managed_restart_refreshes_context_and_counters(self):
        with tempfile.TemporaryDirectory(prefix="ni-native-restart-") as scratch:
            provider = NativeGateProvider(mode="crash")
            first = NativeAgent(provider, scratch)
            second = None
            session_id = "ses_native_restart"
            item_id = "msg_native_restart"
            try:
                first.command("session.create", sessionID=session_id)
                first.command("session.instructions.entry.put", sessionID=session_id, key="restart", value="before")
                first.command("session.prompt", sessionID=session_id, itemID=item_id, text="native restart root")
                first_request = provider.wait_request(1)
                first_index, attempt1 = first.wait_event("attempt.started", lambda event: event_session(event) == session_id)
                first_history = first.command("session.history", sessionID=session_id)["result"]
                self.assertEqual((attempt1.get("itemID"), attempt1.get("step"), attempt1.get("attempt"), attempt1.get("physicalAttempt")), (item_id, 1, 1, 1))
                self.assertEqual(first_history["lastExecution"]["steps"], 1)
                self.assertEqual(first_history["lastExecution"]["physicalAttempts"], 1)
                first_body = json.loads(first_request["body"])
                baseline_block = '<context key="restart">\nbefore\n</context>'
                first_system = list(chat_message_contents(first_body, "system"))
                self.assertEqual(sum(content.count(baseline_block) for content in first_system), 1)
                first.command("session.instructions.entry.put", sessionID=session_id, key="restart", value="wide-\ud800-tail")
                events_before_kill = [event for event in first.events if event_session(event) == session_id]
                self.assertEqual(len(instruction_updates(events_before_kill)), 1)
                first.kill()
                killed = first.process.poll() is not None and first.process.returncode == -signal.SIGKILL
                provider.release_gate.set()
                second = NativeAgent(provider, scratch, reuse=True)
                second_request = provider.wait_request(2)
                await_idle = second.command("session.awaitIdle", sessionID=session_id)
                self.assertTrue(await_idle["ok"])
                history = second.command("session.history", sessionID=session_id)["result"]
                entries = second.command("session.instructions.entry.list", sessionID=session_id)["result"]
                events = [event for event in second.events if event_session(event) == session_id]
                recovery = [event for event in events if public_event_name(event).endswith("recovery.started")]
                attempts = [event for event in events if public_event_name(event).endswith("attempt.started")]
                self.assertTrue(killed)
                self.assertTrue(recovery)
                self.assertTrue(attempts)
                recovered_attempt = attempts[-1]
                self.assertEqual((recovered_attempt.get("itemID"), recovered_attempt.get("step"), recovered_attempt.get("attempt"), recovered_attempt.get("physicalAttempt")), (item_id, 1, 2, 2))
                self.assertFalse(any(public_event_name(event).endswith("retry.scheduled") for event in events))
                updates = instruction_updates(events)
                self.assertEqual(len(updates), 1)
                update = public_event_data(updates[0])
                self.assertEqual(update["revision"], 2)
                self.assertIn("api/restart", update["delta"])
                actual_update_block = 'The context under "restart" changed and supersedes the previous value:\n<context key="restart">\nwide-\ud800-tail\n</context>'
                wire_update_block = 'The context under "restart" changed and supersedes the previous value:\n<context key="restart">\nwide-\ufffd-tail\n</context>'
                self.assertEqual(update.get("text"), actual_update_block)
                self.assertEqual(next(entry["value"] for entry in entries if entry["key"] == "restart"), "wide-\ud800-tail")
                recovered_body = json.loads(second_request["body"])
                recovered_system = list(chat_message_contents(recovered_body, "system"))
                self.assertEqual(sum(content.count(baseline_block) for content in recovered_system), 1)
                self.assertNotIn(wire_update_block, "\n".join(recovered_system))
                wire_update_wrapper = instruction_update_wrapper(wire_update_block)
                self.assertEqual(sum(content.count(wire_update_wrapper) for content in chat_message_contents(recovered_body, "user")), 1)
                wire_text = "\n".join(public_strings(recovered_body))
                self.assertIn("wide-\ufffd-tail", wire_text)
                self.assertNotIn("wide-\ud800-tail", wire_text)
                history_system = list(chat_message_contents({"messages": history["messages"]}, "system"))
                self.assertEqual(sum(content.count(actual_update_block) for content in history_system), 1)
                self.assertEqual(history["lastExecution"]["steps"], 1)
                self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
                self.assertEqual(sum(1 for message in history["messages"] if message.get("itemID") == item_id or message.get("id") == item_id), 1)
                self.assertFalse(any(item.get("itemID") == item_id for item in history["inbox"]))
                report = {"killed": killed, "first_request": first_request, "second_request": second_request, "first_history": first_history, "events_before_kill": events_before_kill, "recovery_events": events, "history": history, "provider_requests": provider.requests}
                (Path(os.environ["OPENCODE_NI_ARTIFACTS"]) / "native-restart-boundary.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
            finally:
                try:
                    if second is not None and second.process.poll() is None:
                        second.close()
                finally:
                    try:
                        if first.process.poll() is None:
                            first.kill()
                    finally:
                        provider.close()

    def test_native_retry_echo_continuation_accounting(self):
        with tempfile.TemporaryDirectory(prefix="ni-native-echo-") as scratch:
            provider = NativeGateProvider(mode="echo-retry")
            agent = NativeAgent(provider, scratch, tool_policy="echo-once")
            session_id = "ses_native_echo_retry"
            item_id = "msg_native_echo_retry"
            try:
                agent.command("session.create", sessionID=session_id)
                agent.command("session.prompt", sessionID=session_id, itemID=item_id, text="echo after retry")
                for number in range(1, 4):
                    provider.wait_request(number)
                agent.command("session.awaitIdle", sessionID=session_id)
                history = agent.command("session.history", sessionID=session_id)["result"]
                events = [event for event in agent.events if event_session(event) == session_id]
                attempts = [event for event in events if public_event_name(event).endswith("attempt.started")]
                tools = [event for event in events if public_event_name(event).endswith("tool.completed")]
                self.assertEqual([(event.get("step"), event.get("attempt"), event.get("physicalAttempt")) for event in attempts], [(1, 1, 1), (1, 2, 2), (2, 1, 3)])
                self.assertEqual(len(tools), 1)
                self.assertEqual(history["lastExecution"]["steps"], 2)
                self.assertEqual(history["lastExecution"]["physicalAttempts"], 3)
                report = {"provider_requests": provider.requests, "attempts": attempts, "tools": tools, "history": history}
                (Path(os.environ["OPENCODE_NI_ARTIFACTS"]) / "native-echo-retry-accounting.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
            finally:
                agent.close()
                provider.close()

    def test_native_recovery_rejects_changed_claim_configuration(self):
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        reports = []
        for suffix, replacement_mode in (("config", "v2"), ("mode", "off")):
            with self.subTest(replacement_mode=replacement_mode), tempfile.TemporaryDirectory(prefix=f"ni-native-claim-{suffix}-") as scratch:
                root = Path(scratch)
                provider = NativeGateProvider(mode="crash")
                original = NativeAgent(provider, root / "profile")
                session_id = f"ses_native_claim_{suffix}"
                item_id = f"msg_native_claim_{suffix}"
                case_report = {"suffix": suffix, "replacement_mode": replacement_mode, "phase": "started", "provider_requests": []}
                cleanup_errors = []
                primary_failure = None
                recovered = None
                try:
                    self.assertTrue(original.command("session.create", sessionID=session_id)["ok"])
                    self.assertTrue(original.command("session.prompt", sessionID=session_id, itemID=item_id, text="claim configuration recovery")["ok"])
                    first_request = provider.wait_request(1)
                    first_history = original.command("session.history", sessionID=session_id)["result"]
                    case_report.update({"first_request": first_request, "first_history": first_history, "phase": "held_claim"})
                    self.assertEqual(first_history["lastExecution"]["status"], "running")
                    original.kill()
                    self.assertEqual(original.process.returncode, -signal.SIGKILL)
                    provider.release_gate.set()

                    changed = list(original.command_args)
                    if replacement_mode == "v2":
                        different_config = root / "different-config"
                        different_config.mkdir()
                        changed[changed.index("--instruction-config") + 1] = str(different_config)
                    else:
                        mode_index = changed.index("--instructions")
                        del changed[mode_index:mode_index + 2]
                        config_index = changed.index("--instruction-config")
                        del changed[config_index:config_index + 2]
                    case_report["changed_argv"] = changed
                    rejected = subprocess.run(changed, cwd=original.directory, env=original.env, check=False, capture_output=True, text=True, timeout=30)
                    public_error = next((line for line in rejected.stderr.splitlines() if "RECOVERY_CONFIG_MISMATCH" in line), "")
                    case_report.update({"mismatch_exit": rejected.returncode, "mismatch_stdout": rejected.stdout, "mismatch_stderr_public_error": public_error, "phase": "mismatch_rejected"})
                    self.assertNotEqual(rejected.returncode, 0)
                    self.assertEqual(rejected.stdout, "")
                    self.assertIn("RECOVERY_CONFIG_MISMATCH", rejected.stderr)
                    self.assertEqual(len(provider.requests), 1)

                    recovered = NativeAgent(provider, root / "profile", reuse=True)
                    provider.wait_request(2)
                    self.assertTrue(recovered.command("session.awaitIdle", sessionID=session_id)["ok"])
                    history = recovered.command("session.history", sessionID=session_id)["result"]
                    events = [event for event in recovered.events if event_session(event) == session_id]
                    self.assertEqual(history["lastExecution"]["status"], "completed")
                    self.assertEqual(history["lastExecution"]["steps"], 1)
                    self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
                    self.assertEqual(sum(1 for message in history["messages"] if message.get("itemID") == item_id or message.get("id") == item_id), 1)
                    self.assertFalse(any(item.get("itemID") == item_id for item in history["inbox"]))
                    self.assertTrue(any(public_event_name(event).endswith("recovery.started") for event in events))
                    self.assertEqual(len(provider.requests), 2)
                    case_report.update({"events": events, "history": history, "phase": "original_profile_recovered"})
                except BaseException as cause:
                    primary_failure = cause
                    case_report["failure"] = {"type": type(cause).__name__, "message": str(cause)}
                finally:
                    if recovered is not None and recovered.process.poll() is None:
                        try:
                            recovered.close()
                        except BaseException as cause:
                            cleanup_errors.append({"resource": "recovered.close", "type": type(cause).__name__, "message": str(cause)})
                            if recovered.process.poll() is None:
                                try:
                                    recovered.kill()
                                except BaseException as kill_cause:
                                    cleanup_errors.append({"resource": "recovered.kill", "type": type(kill_cause).__name__, "message": str(kill_cause)})
                    if original.process.poll() is None:
                        try:
                            original.kill()
                        except BaseException as cause:
                            cleanup_errors.append({"resource": "original.kill", "type": type(cause).__name__, "message": str(cause)})
                    try:
                        provider.close()
                    except BaseException as cause:
                        cleanup_errors.append({"resource": "provider", "type": type(cause).__name__, "message": str(cause)})
                    case_report["provider_requests"] = provider.requests
                    case_report["original_returncode"] = original.process.returncode
                    case_report["cleanup"] = {"original_stopped": original.process.poll() is not None, "recovered_stopped": recovered is None or recovered.process.poll() is not None, "provider_stopped": not provider.thread.is_alive(), "errors": cleanup_errors}
                    reports.append(case_report)
                    try:
                        (artifacts / "native-claim-config-mismatch.json").write_text(json.dumps(reports, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
                    except BaseException as cause:
                        cleanup_errors.append({"resource": "report", "type": type(cause).__name__, "message": str(cause)})
                if primary_failure is not None:
                    raise primary_failure
                self.assertFalse(cleanup_errors, json.dumps(cleanup_errors))

    def test_native_legacy_claim_recovers_with_instructions_off(self):
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        if not LEGACY_BIN.is_absolute() or not LEGACY_BIN.is_file():
            self.fail("setup failure: supplied immutable legacy public producer is unavailable")
        with tempfile.TemporaryDirectory(prefix="ni-native-legacy-claim-") as scratch:
            provider = NativeGateProvider(mode="crash")
            legacy = NativeAgent(provider, scratch, binary=LEGACY_BIN, legacy=True)
            session_id = "ses_native_legacy_claim"
            item_id = "msg_native_legacy_claim"
            report = {"sessionID": session_id, "itemID": item_id, "legacy_command": legacy.command_args}
            recovered = None
            try:
                self.assertNotIn("--instructions", legacy.command_args)
                self.assertNotIn("--instruction-config", legacy.command_args)
                self.assertTrue(legacy.command("session.create", sessionID=session_id)["ok"])
                self.assertTrue(legacy.command("session.prompt", sessionID=session_id, itemID=item_id, text="legacy claim recovery")["ok"])
                report["first_request"] = provider.wait_request(1)
                report["held_history"] = legacy.command("session.history", sessionID=session_id)["result"]
                self.assertEqual(report["held_history"]["lastExecution"]["status"], "running")
                legacy.kill()
                report["legacy_sigkill"] = legacy.process.returncode == -signal.SIGKILL
                self.assertTrue(report["legacy_sigkill"])
                provider.release_gate.set()
                recovered = NativeAgent(provider, scratch, instructions="off", reuse=True)
                self.assertNotIn("--instruction-config", recovered.command_args)
                provider.wait_request(2)
                self.assertTrue(recovered.command("session.awaitIdle", sessionID=session_id)["ok"])
                history = recovered.command("session.history", sessionID=session_id)["result"]
                events = [event for event in recovered.events if event_session(event) == session_id]
                report.update({"recovery_events": events, "history": history, "provider_requests": provider.requests})
                self.assertEqual(history["lastExecution"]["status"], "completed")
                self.assertEqual(sum(1 for message in history["messages"] if message.get("itemID") == item_id or message.get("id") == item_id), 1)
                self.assertFalse(any(item.get("itemID") == item_id for item in history["inbox"]))
                self.assertTrue(any(public_event_name(event).endswith("recovery.started") for event in events))
                self.assertEqual(history["lastExecution"]["steps"], 1)
                self.assertEqual(history["lastExecution"]["physicalAttempts"], 2)
                self.assertEqual(len(provider.requests), 2)
                (artifacts / "native-legacy-claim-off-recovery.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
            finally:
                if recovered is not None and recovered.process.poll() is None:
                    recovered.close()
                if legacy.process.poll() is None:
                    legacy.kill()
                provider.close()

    def test_native_jsonl_raw_number_and_surrogate_boundaries(self):
        artifacts = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifacts.is_absolute() or not artifacts.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        with tempfile.TemporaryDirectory(prefix="ni-native-jsonl-") as scratch:
            provider = NativeGateProvider()
            agent = NativeAgent(provider, scratch)
            session_id = "ses_native_jsonl_boundaries"
            raw_frames = []
            valid_replies = []
            invalid_replies = []
            cleanup_errors = []
            primary_failure = None
            report = {"sessionID": session_id, "phase": "started", "raw_frames": raw_frames, "valid_replies": valid_replies, "invalid_replies": invalid_replies}
            try:
                report["phase"] = "session_created"
                self.assertTrue(agent.command("session.create", sessionID=session_id)["ok"])

                def put(request_id, key, raw_value):
                    frame = f'{{"id":{request_id},"op":"session.instructions.entry.put","sessionID":"{session_id}","key":{json.dumps(key)},"value":{raw_value}}}'
                    raw_frames.append(frame)
                    reply = agent.raw_command(frame, request_id)
                    self.assertEqual(reply.get("id"), request_id)
                    return reply

                values = [
                    (101, "json.zero", "-0"),
                    (102, "json.precision", "9007199254740993"),
                    (103, "json.maximum", "1.7976931348623157e308"),
                    (104, "json.subnormal", "5e-324"),
                    (105, "json.high", '"\\ud800"'),
                    (106, "json.low", '"\\udfff"'),
                    (107, "json.pair", '"\\ud83d\\ude00"'),
                    (108, "json.literal", '"\\\\ud800"'),
                    (109, "json.keys", '{"\\ud800":"lone","\\ufffd":"replacement"}'),
                ]
                for item in values:
                    valid_replies.append(put(*item))
                report["phase"] = "valid_raw_values_stored"
                self.assertTrue(all(reply["ok"] for reply in valid_replies))
                for request_id, key, raw_value in ((110, "json.overflow", "1e400"),):
                    frame = f'{{"id":{request_id},"op":"session.instructions.entry.put","sessionID":"{session_id}","key":{json.dumps(key)},"value":{raw_value}}}'
                    raw_frames.append(frame)
                    reply = agent.raw_command(frame, None)
                    invalid_replies.append(reply)
                    self.assertIsNone(reply.get("id"))
                    self.assertFalse(reply["ok"])
                    self.assertEqual(reply["error"]["code"], "INVALID_REQUEST")
                infinity = f'{{"id":111,"op":"session.instructions.entry.put","sessionID":"{session_id}","key":"json.infinity","value":Infinity}}'
                raw_frames.append(infinity)
                infinity_reply = agent.raw_command(infinity, None)
                invalid_replies.append(infinity_reply)
                self.assertIsNone(infinity_reply.get("id"))
                self.assertFalse(infinity_reply["ok"])
                self.assertEqual(infinity_reply["error"]["code"], "INVALID_REQUEST")
                malformed = f'{{"id":112,"op":"session.instructions.entry.put","sessionID":"{session_id}","key":"json.malformed","value":'
                raw_frames.append(malformed)
                malformed_reply = agent.raw_command(malformed, None)
                invalid_replies.append(malformed_reply)
                self.assertIsNone(malformed_reply.get("id"))
                self.assertFalse(malformed_reply["ok"])
                self.assertEqual(malformed_reply["error"]["code"], "INVALID_REQUEST")
                report["phase"] = "decode_errors_received_with_null_id"
                listed_reply = agent.command("session.instructions.entry.list", sessionID=session_id)
                self.assertTrue(listed_reply["ok"])
                listed = listed_reply["result"]
                report.update({"post_error_list_reply": listed_reply, "phase": "post_error_list_liveness_proved"})

                values_by_key = {item["key"]: item["value"] for item in listed}
                self.assertEqual(values_by_key["json.zero"], 0)
                self.assertEqual(values_by_key["json.precision"], 9007199254740992)
                self.assertEqual(values_by_key["json.maximum"], 1.7976931348623157e308)
                self.assertEqual(values_by_key["json.subnormal"], 5e-324)
                self.assertEqual(values_by_key["json.high"], "\ud800")
                self.assertEqual(values_by_key["json.low"], "\udfff")
                self.assertEqual(values_by_key["json.pair"], "😀")
                self.assertEqual(values_by_key["json.literal"], "\\ud800")
                self.assertEqual(values_by_key["json.keys"], {"\ud800": "lone", "\ufffd": "replacement"})
                self.assertNotIn("json.overflow", values_by_key)
                self.assertNotIn("json.infinity", values_by_key)
                self.assertNotIn("json.malformed", values_by_key)
                distinct_key_object = values_by_key["json.keys"]
                self.assertEqual(len(distinct_key_object), 2)
                report["entries"] = listed

                self.assertTrue(agent.command("session.prompt", sessionID=session_id, itemID="msg_native_jsonl_initial", text="render JSONL boundary values")["ok"])
                first_request = provider.wait_request(1)
                self.assertTrue(agent.command("session.awaitIdle", sessionID=session_id)["ok"])
                first_body = json.loads(first_request["body"])
                first_system = "\n".join(chat_message_contents(first_body, "system"))
                initial_updates = instruction_updates([event for event in agent.events if event_session(event) == session_id])
                self.assertEqual(len(initial_updates), 1)
                initial_delta = public_event_data(initial_updates[0])["delta"]
                self.assertEqual(initial_delta["api/json.high"], hashlib.sha256(b'"\\ud800"').hexdigest())
                object_canonical = b'{"\\ud800":"lone","' + "\ufffd".encode("utf-8") + b'":"replacement"}'
                self.assertEqual(initial_delta["api/json.keys"], hashlib.sha256(object_canonical).hexdigest())
                rendered_blocks = {
                    "json.high": '<context key="json.high">\n\ufffd\n</context>',
                    "json.low": '<context key="json.low">\n\ufffd\n</context>',
                    "json.literal": '<context key="json.literal">\n\\ud800\n</context>',
                    "json.pair": '<context key="json.pair">\n😀\n</context>',
                    "json.keys": '<context key="json.keys">\n{\n  "\\ud800": "lone",\n  "�": "replacement"\n}\n</context>',
                }
                for key, block in rendered_blocks.items():
                    self.assertEqual(first_system.count(block), 1, key)
                first_wire_text = "\n".join(public_strings(first_body))
                self.assertNotIn("\ud800", first_wire_text)
                self.assertNotIn("\udfff", first_wire_text)
                report.update({"first_request": first_request, "first_events": [event for event in agent.events if event_session(event) == session_id], "phase": "first_render_verified"})

                changed = "changed-\ud800-value"
                update = agent.command("session.instructions.entry.put", sessionID=session_id, key="json.high", value=changed)
                self.assertTrue(update["ok"])
                self.assertTrue(agent.command("session.prompt", sessionID=session_id, itemID="msg_native_jsonl_update", text="render changed wide entry")["ok"])
                second_request = provider.wait_request(2)
                self.assertTrue(agent.command("session.awaitIdle", sessionID=session_id)["ok"])
                history = agent.command("session.history", sessionID=session_id)["result"]
                events = [event for event in agent.events if event_session(event) == session_id]
                second_body = json.loads(second_request["body"])
                second_wire = "\n".join(public_strings(second_body))
                self.assertIn("changed-�-value", second_wire)
                self.assertNotIn(changed, second_wire)
                updated = instruction_updates(events)
                self.assertEqual(len(updated), 2)
                update_data = public_event_data(updated[-1])
                self.assertEqual(update_data["revision"], 2)
                self.assertTrue(jsonl_hash(update_data["delta"]["api/json.high"]))
                self.assertIn(changed, update_data.get("text", ""))
                wire_update_text = 'The context under "json.high" changed and supersedes the previous value:\n<context key="json.high">\nchanged-\ufffd-value\n</context>'
                wire_update_wrapper = instruction_update_wrapper(wire_update_text)
                self.assertEqual(sum(content.count(wire_update_wrapper) for content in chat_message_contents(second_body, "user")), 1)
                history_system = "\n".join(chat_message_contents({"messages": history["messages"]}, "system"))
                self.assertIn(changed, history_system)
                self.assertEqual(history["lastExecution"]["status"], "completed")
                report.update({"second_request": second_request, "events": events, "history": history, "phase": "completed"})
            except BaseException as cause:
                primary_failure = cause
                report["failure"] = {"type": type(cause).__name__, "message": str(cause)}
            finally:
                try:
                    agent.close()
                except BaseException as cause:
                    cleanup_errors.append({"resource": "agent", "type": type(cause).__name__, "message": str(cause)})
                    if agent.process.poll() is None:
                        try:
                            agent.kill()
                        except BaseException as kill_cause:
                            cleanup_errors.append({"resource": "agent.kill", "type": type(kill_cause).__name__, "message": str(kill_cause)})
                try:
                    provider.close()
                except BaseException as cause:
                    cleanup_errors.append({"resource": "provider", "type": type(cause).__name__, "message": str(cause)})
                report.update({"raw_frames": raw_frames, "valid_replies": valid_replies, "invalid_replies": invalid_replies, "requests": provider.requests, "events": [event for event in agent.events if event_session(event) == session_id], "cleanup": {"process_stopped": agent.process.poll() is not None, "provider_stopped": not provider.thread.is_alive(), "errors": cleanup_errors}})
                try:
                    (artifacts / "native-jsonl-boundaries.json").write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
                except BaseException as cause:
                    cleanup_errors.append({"resource": "report", "type": type(cause).__name__, "message": str(cause)})
            if primary_failure is not None:
                raise primary_failure
            self.assertFalse(cleanup_errors, json.dumps(cleanup_errors))
            self.assertTrue(report["cleanup"]["process_stopped"])
            self.assertTrue(report["cleanup"]["provider_stopped"])

    def test_public_baseline_unreadable_project_file(self):
        if os.getuid() != 1000:
            self.fail("setup failure: pinned permission stimulus requires ordinary uid 1000")
        if not BASELINE.is_dir() or not BUN.is_file():
            self.fail("setup failure: pinned baseline or Bun executable is unavailable")
        artifact_dir = Path(os.environ.get("OPENCODE_NI_ARTIFACTS", ""))
        if not artifact_dir.is_absolute() or not artifact_dir.is_dir():
            self.fail("setup failure: OPENCODE_NI_ARTIFACTS must name the supplied existing artifact directory")
        report_path = artifact_dir / "baseline-observations.json"
        diagnostics_path = artifact_dir / "baseline-runner-failure.json"

        temporary = tempfile.TemporaryDirectory(prefix="ni05-baseline-")
        with temporary as scratch:
            owned = Path(scratch)
            home = owned / "home"
            xdg = owned / "xdg"
            config = xdg / "opencode"
            project = owned / "project"
            state = owned / "state"
            output = report_path
            for directory in (home, config, project, state):
                directory.mkdir(parents=True)
            (project / ".git").mkdir()

            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "LANG": os.environ.get("LANG", "C.UTF-8"),
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(xdg),
                "OPENCODE_TEST_HOME": str(home),
                "OPENCODE_NI_SDK_ENTRY": str(BASELINE / "packages/sdk/src/index.ts"),
                "OPENCODE_NI_PROJECT": str(project),
                "OPENCODE_NI_CONFIG": str(config),
                "OPENCODE_NI_DATABASE": str(state / "baseline.db"),
                "OPENCODE_NI_REPORT": str(output),
                "OPENCODE_NI_ARTIFACTS": str(artifact_dir),
            }
            result = subprocess.run(
                [str(BUN), "--no-env-file", str(FIXTURE)],
                cwd=BASELINE,
                env=env,
                check=False,
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode != 0:
                diagnostics_path.write_text(
                    json.dumps(
                        {
                            "exit_code": result.returncode,
                            "stdout": sanitized_lines(result.stdout),
                            "stderr": sanitized_lines(result.stderr),
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )

            self.assertEqual(
                result.returncode,
                0,
                f"public baseline fixture failed; see sanitized diagnostics at {diagnostics_path}",
            )
            report = json.loads(output.read_text(encoding="utf-8"))
            temporary.cleanup()
            report["cleanup"]["owned_state_removed"] = not owned.exists()
            report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            self.assertEqual(report["schema_version"], 1)
            self.assertEqual(report["baseline_commit"], "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a")
            self.assertTrue(report["permission_denied_before_sdk"])
            self.assertTrue(report["cleanup"]["permissions_restored"])
            self.assertTrue(report["cleanup"]["sdk_closed"])
            self.assertTrue(report["cleanup"]["provider_stopped"])
            self.assertTrue(report["cleanup"]["owned_state_removed"])
            self.assertTrue(report["observations"]["before_restore"]["attempt_settled"])
            self.assertTrue(report["observations"]["after_restore"]["attempt_settled"])
            self.assertIn("actual_baseline", report)
            self.assertTrue(report["actual_baseline"]["initial_pending_item_present"])
            self.assertFalse(report["actual_baseline"]["initial_visible_user_message_present"])
            self.assertEqual(report["actual_baseline"]["initial_provider_request_count"], 0)
            self.assertTrue(report["actual_baseline"]["after_restore_visible_user_message_present"])
            self.assertEqual(report["actual_baseline"]["after_restore_message_id_occurrences"], 1)
            self.assertFalse(report["actual_baseline"]["after_restore_pending_item_present"])
            self.assertEqual(report["actual_baseline"]["after_restore_primary_model_request_count"], 1)
            self.assertEqual(report["actual_baseline"]["after_restore_primary_wire_count"], 1)
            self.assertTrue(report["actual_baseline"]["wire_correlations_complete"])
            self.assertIn("inbox", report["observations"]["before_restore"])
            self.assertIn("messages", report["observations"]["before_restore"])
            self.assertIn("provider_requests", report["observations"]["before_restore"])
            self.assertIn("events", report["observations"]["before_restore"])
            self.assertIn("inbox", report["observations"]["after_restore"])
            self.assertIn("messages", report["observations"]["after_restore"])
            self.assertIn("provider_requests", report["observations"]["after_restore"])
            self.assertIn("events", report["observations"]["after_restore"])


if __name__ == "__main__":
    unittest.main()
