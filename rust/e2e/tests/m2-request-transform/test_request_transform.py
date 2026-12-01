import hashlib
import http.server
import json
import os
import queue
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE / "plugin.ts"
MODEL = "m2-transform-test"
TOKEN = "synthetic-transform-token-0123456789"


def available(name):
    value = os.environ.get(name)
    if not value or not Path(value).is_absolute():
        raise AssertionError(f"required test setting {name} must name an absolute path")
    return value


class Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, response_plan):
        self.requests = queue.Queue()
        self.response_plan = response_plan
        self.count = 0
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)
                owner.requests.put({"path": self.path, "headers": dict(self.headers), "body": json.loads(body)})
                plan = owner.response_plan[min(owner.count, len(owner.response_plan) - 1)]
                owner.count += 1
                payload = "".join("data: " + json.dumps(chunk, separators=(",", ":")) + "\n\n" for chunk in plan) + "data: [DONE]\n\n"
                encoded = payload.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def log_message(self, *_):
                pass

        super().__init__(("127.0.0.1", 0), Handler)

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.server_port}/v1"

    def next_request(self):
        return self.requests.get(timeout=10)


def header(headers, name):
    return next((value for key, value in headers.items() if key.lower() == name.lower()), None)


def tool_chunk():
    return {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "call-1", "type": "function", "function": {"name": "echo", "arguments": '{"text":"hello"}'}}]}, "finish_reason": "tool_calls"}]}


def text_chunk(text="after-tool"):
    return {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": "stop"}]}


class RequestTransformTests(unittest.TestCase):
    def setUp(self):
        self.binary = available("OPENCODE_RUST_BIN")
        self.bun = available("OPENCODE_BUN")
        self.host = available("OPENCODE_BRIDGE_HOST")
        self.plugin_root = available("OPENCODE_TEST_PLUGIN_ROOT")
        self.effect_root = available("OPENCODE_TEST_EFFECT_ROOT")
        self.output = []
        self.stdout_queues = {}
        self.stdout_readers = {}

    def start_agent(self, root, provider, mode="success", http=False, override_url=None):
        self.output = []
        env = os.environ.copy()
        observations = str(Path(root) / "plugin-observations.jsonl")
        Path(root, "control.json").write_text(json.dumps({"mode": mode, "overrideURL": override_url}))
        (Path(root) / "node_modules/@opencode").mkdir(parents=True)
        (Path(root) / "node_modules/@opencode/plugin").symlink_to(self.plugin_root, target_is_directory=True)
        (Path(root) / "node_modules/effect").symlink_to(self.effect_root, target_is_directory=True)
        args = [self.binary, "serve" if http else "agent", "--db", str(Path(root) / "state.db"), "--directory", str(root), "--base-url", provider.base_url, "--model", MODEL, "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--tool-policy", "auto"]
        if http:
            env["OPENCODE_RUST_HTTP_TOKEN"] = TOKEN
            args.extend(["--port", "0"])
        else:
            args.append("--allow-provider-env")
            args.append("OPENROUTER_API_KEY")
            env["OPENROUTER_API_KEY"] = "synthetic-provider-key"
        process = subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        output = queue.Queue()
        self.stdout_queues[process] = output

        def read_stdout():
            for line in process.stdout:
                output.put(line)
            output.put(None)

        reader = threading.Thread(target=read_stdout, daemon=True)
        self.stdout_readers[process] = reader
        reader.start()
        return process, observations

    def stop_agent(self, process, http_base=None):
        if process.poll() is None:
            if http_base:
                request = urllib.request.Request(http_base + "/experimental/m2/command", json.dumps({"id": "close", "op": "close"}).encode(), {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}, method="POST")
                try:
                    with urllib.request.urlopen(request, timeout=10) as response:
                        self.assertTrue(json.loads(response.read())["ok"])
                except (OSError, urllib.error.URLError):
                    pass
            elif process.stdin and not process.stdin.closed:
                try:
                    process.stdin.write(json.dumps({"id": "close", "op": "close"}) + "\n")
                    process.stdin.flush()
                except (BrokenPipeError, OSError):
                    pass
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
        reader = self.stdout_readers.get(process)
        if reader:
            reader.join(timeout=1)
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream and not stream.closed:
                stream.close()

    def close_naturally(self, process, http_base=None):
        self.assertIsNone(process.poll(), "process must be running before public close")
        close_request = urllib.request.Request(http_base + "/experimental/m2/command", json.dumps({"id": "close", "op": "close"}).encode(), {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}, method="POST") if http_base else None
        close_line = json.dumps({"id": "close", "op": "close"}) + "\n"
        started = time.monotonic()
        deadline = started + 10
        remaining = lambda: max(0.001, deadline - time.monotonic())
        if http_base:
            with urllib.request.urlopen(close_request, timeout=remaining()) as response:
                self.assertTrue(json.loads(response.read())["ok"])
        else:
            process.stdin.write(close_line)
            process.stdin.flush()
            while True:
                value = json.loads(self.read_line(process, remaining()))
                self.output.append(value)
                if value.get("id") == "close":
                    self.assertTrue(value["ok"])
                    break
        try:
            process.wait(timeout=remaining())
        except subprocess.TimeoutExpired as error:
            raise AssertionError("public close did not exit naturally within 10 seconds") from error
        self.assertEqual(process.returncode, 0)
        self.assertLessEqual(time.monotonic() - started, 10)

    def read_line(self, process, timeout=10):
        try:
            line = self.stdout_queues[process].get(timeout=timeout)
        except queue.Empty as error:
            events = [{key: row[key] for key in ("event", "sessionID", "itemID", "code") if key in row} for row in self.output if row.get("event")]
            raise AssertionError(f"timed out waiting for process output; public_events={json.dumps(events, separators=(',', ':'))}") from error
        if line is None:
            raise AssertionError("process ended before expected output")
        return line

    def command(self, process, request_id, op, timeout=10, **fields):
        process.stdin.write(json.dumps({"id": request_id, "op": op, **fields}) + "\n")
        process.stdin.flush()
        deadline = time.monotonic() + timeout
        while True:
            value = json.loads(self.read_line(process, max(0.001, deadline - time.monotonic())))
            self.output.append(value)
            if value.get("id") == request_id:
                return value

    def await_terminal(self, process, session_id, item_id):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            value = json.loads(self.read_line(process, max(0.01, deadline - time.monotonic())))
            self.output.append(value)
            if value.get("sessionID") == session_id and value.get("itemID") == item_id and value.get("event") in ("execution.failed", "execution.completed"):
                return value
        raise AssertionError("execution terminal event timed out")

    def test_jsonl_hook_changes_real_request_and_retry_remains_usable(self):
        provider = Provider([[tool_chunk()], [text_chunk()], [tool_chunk()], [text_chunk()]])
        thread = threading.Thread(target=provider.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory(prefix="m2-transform-") as temp:
                root = Path(temp)
                plugin = root / "plugin.ts"
                shutil.copyfile(PLUGIN, plugin)
                process, observations = self.start_agent(root, provider)
                try:
                    ready = json.loads(self.read_line(process))
                    self.assertEqual(ready, {"event": "ready", "protocol": "m2a/2"})
                    created = self.command(process, "create", "session.create", sessionID="session-a", plugins={"mode": "effect", "paths": [str(plugin)]})
                    self.assertTrue(created["ok"])
                    prompt = self.command(process, "prompt", "session.prompt", sessionID="session-a", itemID="item-a", text="original prompt")
                    self.assertTrue(prompt["ok"])
                    first = provider.next_request()
                    self.assertEqual(first["path"], "/v1/chat/completions")
                    self.assertEqual(header(first["headers"], "x-pr-boundary"), "PR_MODEL_HEADER")
                    self.assertEqual(first["body"]["model"], MODEL)
                    self.assertEqual(first["body"]["messages"][-1], {"role": "user", "content": "original prompt"})
                    terminal = self.await_terminal(process, "session-a", "item-a")
                    self.assertEqual(terminal["event"], "execution.completed")
                    history = self.command(process, "history", "session.history", sessionID="session-a")
                    self.assertTrue(history["ok"])
                    second = provider.next_request()
                    self.assertEqual(second["body"]["messages"][-1]["role"], "tool")
                    self.assertEqual(second["body"]["messages"][-1]["content"], "JS:hello")
                    self.assertEqual([message["role"] for message in history["result"]["messages"]], ["user", "assistant", "tool", "assistant"])
                    self.assertEqual(history["result"]["messages"][2]["content"], "JS:hello")
                    self.assertEqual(history["result"]["messages"][3]["content"], "after-tool")
                    self.assertEqual(process.poll(), None)
                finally:
                    try:
                        self.close_naturally(process)
                    finally:
                        self.stop_agent(process)
                marker = root / "observations.jsonl"
                self.assertLessEqual(marker.stat().st_size, 4096)
                records = [json.loads(line) for line in marker.read_text().splitlines()]
                self.assertIn({"event": "cleanup"}, records)
        finally:
            provider.shutdown()
            provider.server_close()


    def test_hook_failure_and_invalid_url_are_sanitized_and_retryable(self):
        for mode in ("throw", "invalid-url"):
            with self.subTest(mode=mode):
                provider = Provider([[tool_chunk()], [text_chunk()]])
                threading.Thread(target=provider.serve_forever, daemon=True).start()
                try:
                    with tempfile.TemporaryDirectory(prefix="m2-transform-error-") as temp:
                        root = Path(temp)
                        plugin = root / "plugin.ts"
                        shutil.copyfile(PLUGIN, plugin)
                        process, _ = self.start_agent(root, provider, mode=mode)
                        try:
                            self.assertEqual(json.loads(self.read_line(process))["event"], "ready")
                            self.assertTrue(self.command(process, "create", "session.create", sessionID="error-session", plugins={"mode": "effect", "paths": [str(plugin)]})["ok"])
                            self.assertTrue(self.command(process, "bad", "session.prompt", sessionID="error-session", itemID="bad-item", text="first")["ok"])
                            failure = self.await_terminal(process, "error-session", "bad-item")
                            self.assertEqual(failure["event"], "execution.failed")
                            self.assertEqual(failure.get("code"), "BRIDGE_FAILED")
                            self.assertTrue(provider.requests.empty())
                            terminal_events = [row for row in self.output if row.get("sessionID") == "error-session" and row.get("itemID") == "bad-item" and row.get("event") in ("execution.failed", "execution.completed", "execution.interrupted")]
                            self.assertEqual(terminal_events, [failure])
                            self.assertNotIn("PRIVATE_TRANSFORM_FAILURE", json.dumps(self.output))
                            failed_history = self.command(process, "failed-history", "session.history", sessionID="error-session")["result"]
                            self.assertEqual(failed_history["lastExecution"]["status"], "failed")
                            self.assertEqual([message["role"] for message in failed_history["messages"]], ["user"])
                            self.assertTrue(self.command(process, "retry", "session.prompt", sessionID="error-session", itemID="retry-item", text="second")["ok"])
                            self.assertEqual(provider.next_request()["body"]["messages"][-1]["content"], "second")
                            self.assertEqual(self.await_terminal(process, "error-session", "retry-item")["event"], "execution.completed")
                            self.assertEqual(provider.next_request()["body"]["messages"][-1]["content"], "JS:hello")
                            history = self.command(process, "history", "session.history", sessionID="error-session")["result"]
                            self.assertEqual(history["lastExecution"]["status"], "completed")
                        finally:
                            try:
                                self.close_naturally(process)
                            finally:
                                self.stop_agent(process)
                        marker = root / "observations.jsonl"
                        self.assertLessEqual(marker.stat().st_size, 4096)
                        self.assertIn({"event": "cleanup"}, [json.loads(line) for line in marker.read_text().splitlines()])
                finally:
                    provider.shutdown()
                    provider.server_close()

    def test_http_transport_routes_command_and_events(self):
        provider = Provider([[tool_chunk()], [text_chunk()]])
        threading.Thread(target=provider.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory(prefix="m2-transform-http-") as temp:
                root = Path(temp)
                plugin = root / "plugin.ts"
                shutil.copyfile(PLUGIN, plugin)
                process, observations = self.start_agent(root, provider, http=True)
                base = None
                try:
                    ready = json.loads(self.read_line(process))
                    self.assertEqual(ready["protocol"], "m2b/2")
                    base = ready["url"]
                    headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
                    events = urllib.request.urlopen(urllib.request.Request(base + "/experimental/m2/events", headers={"Authorization": f"Bearer {TOKEN}"}), timeout=5)
                    self.assertIn(b'"protocol":"m2b/2"', events.readline() + events.readline())
                    # Session selection and prompt admission are public HTTP commands.
                    for ident, op, fields in [("create", "session.create", {"sessionID": "http-session", "plugins": {"mode": "effect", "paths": [str(plugin)]}}), ("prompt", "session.prompt", {"sessionID": "http-session", "itemID": "http-item", "text": "http prompt"})]:
                        body = json.dumps({"id": ident, "op": op, **fields}).encode()
                        request = urllib.request.Request(base + "/experimental/m2/command", body, headers, method="POST")
                        with urllib.request.urlopen(request, timeout=5) as response:
                            result = json.loads(response.read())
                        self.assertTrue(result["ok"])
                    received = provider.next_request()
                    self.assertEqual(header(received["headers"], "x-pr-boundary"), "PR_MODEL_HEADER")
                    self.assertEqual(received["body"]["messages"][-1]["content"], "http prompt")
                    event_payload = None
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        line = events.readline()
                        if line.startswith(b"data: "):
                            event_payload = json.loads(line[6:])
                            if event_payload.get("event") == "execution.completed":
                                break
                    self.assertIsNotNone(event_payload)
                    self.assertEqual(event_payload["event"], "execution.completed")
                    events.close()
                    second = provider.next_request()
                    self.assertEqual(second["body"]["messages"][-1]["content"], "JS:hello")
                    history_body = json.dumps({"id": "history", "op": "session.history", "sessionID": "http-session"}).encode()
                    with urllib.request.urlopen(urllib.request.Request(base + "/experimental/m2/command", history_body, headers, method="POST"), timeout=5) as response:
                        history = json.loads(response.read())["result"]
                    self.assertEqual(history["messages"][-1]["content"], "after-tool")
                finally:
                    try:
                        self.close_naturally(process, base)
                    finally:
                        self.stop_agent(process, base)
                marker = root / "observations.jsonl"
                self.assertLessEqual(marker.stat().st_size, 4096)
                self.assertIn({"event": "cleanup"}, [json.loads(line) for line in marker.read_text().splitlines()])
        finally:
            provider.shutdown()
            provider.server_close()


    def test_http_hook_failure_is_sanitized_and_same_runtime_can_retry(self):
        provider = Provider([[tool_chunk()], [text_chunk()]])
        threading.Thread(target=provider.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory(prefix="m2-transform-http-error-") as temp:
                root = Path(temp)
                plugin = root / "plugin.ts"
                shutil.copyfile(PLUGIN, plugin)
                process, _ = self.start_agent(root, provider, mode="throw", http=True)
                events = None
                base = None
                try:
                    ready = json.loads(self.read_line(process))
                    self.assertEqual(ready["protocol"], "m2b/2")
                    base = ready["url"]
                    headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
                    events = urllib.request.urlopen(urllib.request.Request(base + "/experimental/m2/events", headers={"Authorization": f"Bearer {TOKEN}"}), timeout=10)
                    self.assertIn(b'"protocol":"m2b/2"', events.readline() + events.readline())

                    def post(ident, op, **fields):
                        body = json.dumps({"id": ident, "op": op, **fields}).encode()
                        request = urllib.request.Request(base + "/experimental/m2/command", body, headers, method="POST")
                        with urllib.request.urlopen(request, timeout=10) as response:
                            return json.loads(response.read())

                    self.assertTrue(post("create", "session.create", sessionID="http-error-session", plugins={"mode": "effect", "paths": [str(plugin)]})["ok"])
                    self.assertTrue(post("bad", "session.prompt", sessionID="http-error-session", itemID="bad-item", text="first")["ok"])
                    failure = None
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        line = events.readline()
                        if not line.startswith(b"data: "):
                            continue
                        payload = json.loads(line[6:])
                        if payload.get("sessionID") == "http-error-session" and payload.get("itemID") == "bad-item" and payload.get("event") in ("execution.failed", "execution.completed", "execution.interrupted"):
                            failure = payload
                            break
                    self.assertIsNotNone(failure)
                    self.assertEqual(failure["event"], "execution.failed")
                    self.assertEqual(failure.get("code"), "BRIDGE_FAILED")
                    self.assertTrue(provider.requests.empty())
                    self.assertNotIn("PRIVATE_TRANSFORM_FAILURE", json.dumps(failure))

                    failed_history = post("failed-history", "session.history", sessionID="http-error-session")["result"]
                    self.assertEqual(failed_history["lastExecution"]["status"], "failed")
                    self.assertEqual([message["role"] for message in failed_history["messages"]], ["user"])
                    self.assertTrue(post("retry", "session.prompt", sessionID="http-error-session", itemID="retry-item", text="second")["ok"])
                    self.assertEqual(provider.next_request()["body"]["messages"][-1]["content"], "second")
                    completed = None
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        line = events.readline()
                        if not line.startswith(b"data: "):
                            continue
                        payload = json.loads(line[6:])
                        if payload.get("sessionID") == "http-error-session" and payload.get("itemID") == "retry-item" and payload.get("event") in ("execution.failed", "execution.completed", "execution.interrupted"):
                            completed = payload
                            break
                    self.assertIsNotNone(completed)
                    self.assertEqual(completed["event"], "execution.completed")
                    self.assertEqual(provider.next_request()["body"]["messages"][-1]["content"], "JS:hello")
                    history = post("history", "session.history", sessionID="http-error-session")["result"]
                    self.assertEqual(history["lastExecution"]["status"], "completed")
                finally:
                    if events:
                        events.close()
                    try:
                        self.close_naturally(process, base)
                    finally:
                        self.stop_agent(process, base)
                marker = root / "observations.jsonl"
                self.assertLessEqual(marker.stat().st_size, 4096)
                self.assertIn({"event": "cleanup"}, [json.loads(line) for line in marker.read_text().splitlines()])
        finally:
            provider.shutdown()
            provider.server_close()

    def test_fresh_profile_without_plugin_selection_has_no_transform(self):
        provider = Provider([[text_chunk()]])
        threading.Thread(target=provider.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory(prefix="m2-transform-fresh-") as temp:
                root = Path(temp)
                process, _ = self.start_agent(root, provider)
                try:
                    self.assertEqual(json.loads(self.read_line(process))["event"], "ready")
                    self.assertTrue(self.command(process, "create", "session.create", sessionID="fresh-session")["ok"])
                    self.assertTrue(self.command(process, "prompt", "session.prompt", sessionID="fresh-session", itemID="fresh-item", text="unselected prompt")["ok"])
                    received = provider.next_request()
                    self.assertEqual(received["body"]["messages"][-1]["content"], "unselected prompt")
                    self.assertIsNone(header(received["headers"], "x-pr-boundary"))
                    self.assertEqual(self.await_terminal(process, "fresh-session", "fresh-item")["event"], "execution.completed")
                finally:
                    self.stop_agent(process)
                self.assertEqual(process.returncode, 0)
        finally:
            provider.shutdown()
            provider.server_close()

    def test_base_url_override_and_session_isolation(self):
        original = Provider([[text_chunk()]])
        selected = Provider([[text_chunk()]])
        threading.Thread(target=original.serve_forever, daemon=True).start()
        threading.Thread(target=selected.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory(prefix="m2-transform-url-") as temp:
                root = Path(temp)
                plugin = root / "plugin.ts"
                shutil.copyfile(PLUGIN, plugin)
                process, _ = self.start_agent(root, original, mode="override-url", override_url=selected.base_url)
                try:
                    self.assertEqual(json.loads(self.read_line(process))["event"], "ready")
                    self.assertTrue(self.command(process, "create-a", "session.create", sessionID="with-hook", plugins={"mode": "effect", "paths": [str(plugin)]})["ok"])
                    self.assertTrue(self.command(process, "create-b", "session.create", sessionID="without-hook")["ok"])
                    self.assertTrue(self.command(process, "prompt-a", "session.prompt", sessionID="with-hook", itemID="item-a", text="selected")["ok"])
                    self.assertTrue(self.command(process, "prompt-b", "session.prompt", sessionID="without-hook", itemID="item-b", text="unselected")["ok"])
                    routed = selected.next_request()
                    untouched = original.next_request()
                    self.assertEqual(routed["path"], "/v1/chat/completions")
                    self.assertEqual(header(routed["headers"], "x-pr-boundary"), "PR_MODEL_HEADER")
                    self.assertEqual(untouched["path"], "/v1/chat/completions")
                    self.assertIsNone(header(untouched["headers"], "x-pr-boundary"))
                    self.assertEqual(routed["body"]["messages"][-1]["content"], "selected")
                    self.assertEqual(untouched["body"]["messages"][-1]["content"], "unselected")
                    self.assertEqual(self.await_terminal(process, "with-hook", "item-a")["event"], "execution.completed")
                    self.assertEqual(self.await_terminal(process, "without-hook", "item-b")["event"], "execution.completed")
                finally:
                    try:
                        self.close_naturally(process)
                    finally:
                        self.stop_agent(process)
                marker = root / "observations.jsonl"
                self.assertLessEqual(marker.stat().st_size, 4096)
                self.assertIn({"event": "cleanup"}, [json.loads(line) for line in marker.read_text().splitlines()])
        finally:
            original.shutdown()
            original.server_close()
            selected.shutdown()
            selected.server_close()

    def test_callback_fixture_hash_and_plugin_bytes_are_stable(self):
        fixture = Path(__file__).parents[4] / "specs/evidence/rust-m2-request-transform/model-request.callback"
        callback = fixture.read_bytes()
        self.assertEqual(hashlib.sha256(callback).hexdigest(), "e956867e21dfcc7007dc997c6f0c6eec7c1f826a90d66725dbf3032e9691df85")
        self.assertIn(callback, PLUGIN.read_bytes())


if __name__ == "__main__":
    unittest.main()
