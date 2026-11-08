"""Public black-box coverage for the bounded M2C live harness."""

import json
import http.client
import os
import queue
import signal
import shlex
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "rust" / "tools" / "m2c-live.ts"
BIN = os.environ.get("OPENCODE_RUST_BIN", "")
BUN = os.environ.get("OPENCODE_BUN", "")
HOST = os.environ.get("OPENCODE_BRIDGE_HOST", "")
TOKEN = "m2c-test-token-without-real-credentials-0123456789"
KEY = "sk-m2c-synthetic-test-key"


def catalog(*models):
    return {"data": list(models)}


def model(name, prompt="0.000001", completion="0.000002", *, tools=True, modalities=("text",)):
    params = ["tools", "tool_choice"] if tools else []
    return {
        "id": name,
        "architecture": {"input_modalities": list(modalities), "output_modalities": ["text"]},
        "pricing": {"prompt": prompt, "completion": completion},
        "supported_parameters": params,
    }


class FixtureState:
    def __init__(self, catalog_body=None, responses=None, *, catalog_status=200, kill_pid_file=None):
        self.catalog_body = catalog_body if catalog_body is not None else catalog(model("fixture/model"))
        self.catalog_status = catalog_status
        self.responses = queue.Queue()
        for response in responses or []:
            self.responses.put(response)
        self.records = []
        self.lock = threading.Lock()
        self.cancel_gate = threading.Event()
        self.kill_pid_file = kill_pid_file
        self.first_post_at = None


def sse_frames(*parts):
    return "".join("data: " + json.dumps(part, separators=(",", ":"), ensure_ascii=False) + "\n\n" for part in parts)


def sse(*parts):
    return sse_frames(*parts) + "data: [DONE]\n\n"


def accounting(finish, delta=None):
    return {"choices": [{"index": 0, "delta": delta if delta is not None else {"role": "assistant", "content": ""}, "finish_reason": finish, "native_finish_reason": finish}], "usage": {"prompt_tokens": 8, "completion_tokens": 4, "total_tokens": 12}}


class FixtureServer:
    def __init__(self, state):
        self.state = state

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_):
                return

            def do_GET(self):
                with state.lock:
                    state.records.append(("GET", self.path, dict(self.headers), b""))
                if self.path.endswith("/models"):
                    body = json.dumps(state.catalog_body).encode()
                    self.send_response(state.catalog_status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_error(404)

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                with state.lock:
                    state.records.append(("POST", self.path, dict(self.headers), body))
                    if state.first_post_at is None:
                        state.first_post_at = time.monotonic()
                if state.kill_pid_file:
                    pid = int(Path(state.kill_pid_file).read_text().strip())
                    os.kill(pid, signal.SIGTERM)
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        try:
                            os.kill(pid, 0)
                        except ProcessLookupError:
                            break
                        time.sleep(0.05)
                    self.close_connection = True
                    return
                response = state.responses.get() if not state.responses.empty() else {"status": 500, "body": b"unavailable"}
                self.send_response(response.get("status", 200))
                self.send_header("Content-Type", "text/event-stream")
                if response.get("hold"):
                    self.send_header("Connection", "keep-alive")
                    self.end_headers()
                    self.wfile.write(response["body"])
                    self.wfile.flush()
                    state.cancel_gate.wait(response.get("hold_seconds", 8))
                    self.close_connection = True
                    return
                payload = response.get("body", b"")
                if isinstance(payload, str):
                    payload = payload.encode()
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                for part in response.get("fragments", (payload,)):
                    self.wfile.write(part)
                    self.wfile.flush()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def base_url(self):
        return "http://127.0.0.1:%d" % self.server.server_address[1]

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)


def env_for(tmp, *, key=True, rust_bin=BIN):
    env = os.environ.copy()
    env.pop("OPENROUTER_API_KEY", None)
    env["OPENCODE_RUST_BIN"] = rust_bin
    env["OPENCODE_BUN"] = BUN
    env["OPENCODE_BRIDGE_HOST"] = HOST
    if key:
        env["OPENROUTER_API_KEY"] = KEY
    else:
        env["OPENROUTER_API_KEY"] = ""
    env["OPENCODE_RUST_HTTP_TOKEN"] = TOKEN
    env["OPENCODE_TEST_HOME"] = str(tmp)
    env["TMPDIR"] = str(tmp)
    env["XDG_CONFIG_HOME"] = str(tmp / "config")
    env["XDG_DATA_HOME"] = str(tmp / "data")
    env["XDG_CACHE_HOME"] = str(tmp / "cache")
    env["XDG_STATE_HOME"] = str(tmp / "state")
    return env


class LiveHarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not all((BIN, BUN, HOST)):
            raise unittest.SkipTest("coordinator must supply the three absolute runtime paths")

    def invoke(self, args, *, base=None, key=True, timeout=35, rust_bin=BIN):
        with tempfile.TemporaryDirectory(prefix="m2c-live-") as tmpdir:
            proc = subprocess.Popen(
                [BUN, "--no-env-file", str(HARNESS), *args], cwd=tmpdir, env=env_for(Path(tmpdir), key=key, rust_bin=rust_bin),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            outq, errq = queue.Queue(), queue.Queue()
            out_reader = threading.Thread(target=lambda: outq.put(proc.stdout.read()), daemon=True)
            err_reader = threading.Thread(target=lambda: errq.put(proc.stderr.read()), daemon=True)
            out_reader.start()
            err_reader.start()
            try:
                code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
                self.fail("public harness exceeded bounded test deadline")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=3)
                out_reader.join(timeout=2)
                err_reader.join(timeout=2)
                proc.stdout.close()
                proc.stderr.close()
            stdout = outq.get_nowait().decode("utf-8", "replace") if not outq.empty() else ""
            stderr = errq.get_nowait().decode("utf-8", "replace") if not errq.empty() else ""
            self.assertNotIn(KEY, stdout + stderr)
            self.assertNotIn(TOKEN, stdout + stderr)
            self.assertNotIn("fixture-hostile-provider-error", stdout + stderr)
            return code, stdout, stderr

    def run_with_fixture(self, responses, *, extra=(), catalog_body=None, catalog_status=200, key=True):
        state = FixtureState(catalog_body, responses, catalog_status=catalog_status)
        with FixtureServer(state) as fixture:
            code, stdout, stderr = self.invoke(
                ["--run", "--fixture-base-url", fixture.base_url, *extra], key=key, timeout=180
            )
        report = json.loads(stdout)
        return code, report, stderr, state.records

    def test_plan_is_catalog_only_and_uses_deterministic_price_ties(self):
        body = catalog(
            model("z/tie", "0.000001", "0.000003"),
            model("b/tie", "0.000002", "0.000002"),
            model("a/tie", "0.000002", "0.000002"),
            model("free/model-free", "0", "0"),
            model("image/input", modalities=("image",)),
        )
        state = FixtureState(body)
        with FixtureServer(state) as fixture:
            code, stdout, _ = self.invoke(["--plan", "--fixture-base-url", fixture.base_url])
        report = json.loads(stdout)
        self.assertEqual(code, 0)
        self.assertEqual(report["mode"], "plan")
        self.assertEqual(report["selected_model"]["id"], "a/tie")
        self.assertEqual(len([r for r in state.records if r[0] == "GET"]), 1)
        self.assertEqual(len([r for r in state.records if r[0] == "POST"]), 0)
        self.assertFalse(report["native_rust_qualified"])
        self.assertFalse(report["full_m2_qualified"])

    def test_invalid_cli_and_fixture_urls_fail_without_network(self):
        for args in ([], ["--run", "--plan"], ["--plan", "--plan"], ["--plan", "--fixture-base-url", "https://127.0.0.1:9"], ["--plan", "--fixture-base-url", "http://localhost:9"], ["--plan", "--fixture-base-url", "http://user@127.0.0.1:9"], ["--plan", "--fixture-base-url", "http://127.0.0.1:9/path?query=1"], ["--plan", "--fixture-base-url", "http://127.0.0.1:9/#fragment"], ["--plan", "--fixture-base-url", "http://127.0.0.1:0"], ["--plan", "--fixture-base-url", "http://127.0.0.1:65536"], ["--plan", "--fixture-base-url", "http://127.0.0.1:999999999999"]):
            with self.subTest(args=args):
                code, stdout, _ = self.invoke(args)
                self.assertNotEqual(code, 0)
                report = json.loads(stdout)
                self.assertEqual(report["status"], "fail")
                self.assertEqual(report["stop_reason"], "invalid arguments")

    def test_stream_only_invalid_combinations_fail_before_network(self):
        state = FixtureState()
        with FixtureServer(state) as fixture:
            for args in (
                ["--plan", "--stream-only", "--fixture-base-url", fixture.base_url],
                ["--run", "--stream-only", "--stream-only", "--fixture-base-url", fixture.base_url],
                ["--stream-only", "--fixture-base-url", fixture.base_url],
            ):
                with self.subTest(args=args):
                    code, stdout, _ = self.invoke(args)
                    report = json.loads(stdout)
                    self.assertNotEqual(code, 0)
                    self.assertEqual(report["stop_reason"], "invalid arguments")
        self.assertEqual(state.records, [])

    def test_missing_key_blocks_before_catalog_and_secret_never_in_report(self):
        state = FixtureState()
        with FixtureServer(state) as fixture:
            code, stdout, _ = self.invoke(["--run", "--fixture-base-url", "http://127.0.0.1:80"], key=False)
        report = json.loads(stdout)
        self.assertNotEqual(code, 0)
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["stop_reason"], "OPENROUTER_API_KEY required")
        self.assertEqual(state.records, [])

    def test_catalog_unavailable_and_no_eligible_candidate_do_not_call_provider(self):
        for body, status, reason in ((catalog(), 500, "catalog unavailable"), (catalog(model("free/only-free", "0", "0")), 200, "no eligible candidates")):
            code, report, _, records = self.run_with_fixture([], catalog_body=body, catalog_status=status)
            self.assertNotEqual(code, 0)
            self.assertEqual(report["status"], "blocked")
            self.assertEqual(report["stop_reason"], reason)
            self.assertFalse(any(r[0] == "POST" for r in records))

    def test_fixture_catalog_is_unauthenticated_and_key_is_not_sent_to_catalog(self):
        _, report, _, records = self.run_with_fixture([])
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["stop_reason"], "provider unavailable")
        self.assertEqual(report["checks"][0]["status"], "blocked")
        self.assertEqual(report["checks"][0]["reason"], "provider unavailable")
        self.assertEqual(report["checks"][0]["steps"], 1)
        self.assertEqual(report["requests_attempted"], 1)
        catalog_request = next(r for r in records if r[0] == "GET")
        self.assertFalse(any(k.lower() == "authorization" for k in catalog_request[2]))
        self.assertNotIn(KEY.encode(), catalog_request[3])

    def test_native_options_reject_invalid_values_before_readiness(self):
        with tempfile.TemporaryDirectory(prefix="m2c-cli-") as tmpdir:
            tmp = Path(tmpdir)
            base = [BIN, "serve", "--db", str(tmp / "db.sqlite"), "--directory", str(tmp), "--base-url", "http://127.0.0.1:9", "--model", "fixture/model", "--bun", BUN, "--host", HOST]
            for option in (("--max-steps", "0"), ("--max-steps", "5"), ("--max-steps", "1.5"), ("--max-steps", "1", "--max-steps", "2"), ("--openrouter-price-cap", "1,2,3"), ("--openrouter-price-cap", "0,2"), ("--openrouter-price-cap", "NaN,2"), ("--tool-policy",), ("--tool-policy", "invalid"), ("--tool-policy", "auto", "--tool-policy", "none")):
                with self.subTest(option=option):
                    result = subprocess.run(base + list(option), cwd=tmp, env=env_for(tmp), capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, b"")

    def test_native_provider_cap_is_exact_and_default_is_unchanged(self):
        for cap in (None, ("--openrouter-price-cap", "1.25,2.5")):
            state = FixtureState(responses=[{"body": sse({"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-max-step", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "M2C_TOOL_OK"})}}]}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}, accounting("tool_calls"))}])
            with tempfile.TemporaryDirectory(prefix="m2c-native-") as tmpdir, FixtureServer(state) as fixture:
                tmp = Path(tmpdir)
                env = env_for(tmp)
                args = [BIN, "serve", "--db", str(tmp / "db.sqlite"), "--directory", str(tmp), "--base-url", fixture.base_url, "--model", "fixture/model", "--bun", BUN, "--host", HOST, "--port", "0", "--max-steps", "1"]
                if cap:
                    args.extend(cap)
                proc = subprocess.Popen(args, cwd=tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
                ready = queue.Queue()
                errors = queue.Queue()
                stdout_reader = threading.Thread(target=lambda: ready.put(proc.stdout.readline()), daemon=True)
                stderr_reader = threading.Thread(target=lambda: errors.put(proc.stderr.read()), daemon=True)
                stdout_reader.start()
                stderr_reader.start()
                connection = None
                connections = []
                try:
                    line = ready.get(timeout=75)
                    startup = json.loads(line)
                    self.assertEqual(startup["event"], "ready")
                    self.assertEqual(startup["protocol"], "m2b/2")
                    host, port = startup["url"].removeprefix("http://").split(":")
                    connection = http.client.HTTPConnection(host, int(port), timeout=45)
                    connections.append(connection)
                    connection.request("GET", "/experimental/m2/events", headers={"Authorization": "Bearer " + TOKEN})
                    events = connection.getresponse()
                    self.assertEqual(events.status, 200)
                    while events.readline().strip():
                        pass

                    def command(value):
                        command_connection = http.client.HTTPConnection(host, int(port), timeout=10)
                        connections.append(command_connection)
                        command_connection.request("POST", "/experimental/m2/command", body=json.dumps(value), headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
                        response = command_connection.getresponse()
                        result = json.loads(response.read())
                        self.assertEqual(response.status, 200)
                        self.assertTrue(result["ok"])
                        command_connection.close()
                        return result["result"]

                    command({"id": "m2c-create", "op": "session.create", "sessionID": "m2c-session"})
                    command({"id": "m2c-prompt", "op": "session.prompt", "sessionID": "m2c-session", "itemID": "m2c-item", "text": "Say a short greeting."})
                    failure = None
                    text_deltas = []
                    while failure is None:
                        event_name = b""
                        data = b""
                        while True:
                            record = events.readline()
                            if not record:
                                self.fail("native event stream closed before public completion")
                            if record.startswith(b"event: "):
                                event_name = record[7:].strip()
                            if record.startswith(b"data: "):
                                data = record[6:].strip()
                            if not record.strip():
                                break
                        if event_name == b"execution.completed":
                            self.fail("one-step limit unexpectedly completed the tool continuation")
                        if event_name == b"text.delta":
                            text_deltas.append(json.loads(data).get("content"))
                        if event_name == b"execution.failed":
                            failure = json.loads(data)
                    self.assertEqual(failure["code"], "LIMIT_EXCEEDED")
                    self.assertEqual(text_deltas, [])
                    history = command({"id": "m2c-history", "op": "session.history", "sessionID": "m2c-session"})
                    self.assertEqual(len([message for message in history["messages"] if message["role"] == "assistant" and message.get("tool_calls")]), 1)
                    self.assertEqual(len([message for message in history["messages"] if message["role"] == "tool" and message["content"] == "JS:M2C_TOOL_OK"]), 1)
                    self.assertEqual(len([message for message in history["messages"] if message["role"] == "assistant" and not message.get("tool_calls")]), 0)
                    command({"id": "m2c-close", "op": "close"})
                    self.assertEqual(proc.wait(timeout=10), 0)
                    requests = [r for r in state.records if r[0] == "POST"]
                    self.assertEqual(len(requests), 1)
                    body = json.loads(requests[0][3])
                    self.assertEqual(body["max_tokens"], 256)
                    self.assertEqual(body["tool_choice"], "auto")
                    if cap:
                        self.assertEqual(body.get("provider"), {"sort": "price", "require_parameters": True, "allow_fallbacks": False, "max_price": {"prompt": 1.25, "completion": 2.5, "request": 0}})
                    else:
                        self.assertNotIn("provider", body)
                finally:
                    for handle in connections:
                        handle.close()
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=5)
                    if proc.stdout:
                        proc.stdout.close()
                    if proc.stderr:
                        proc.stderr.close()
                    stdout_reader.join(timeout=2)
                    stderr_reader.join(timeout=2)

    def test_native_none_policy_rejects_tool_calls_before_js_or_persistence(self):
        response = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-none-call", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "must-not-run"})}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            accounting("tool_calls"),
        )
        state = FixtureState(responses=[{"body": response}])
        with tempfile.TemporaryDirectory(prefix="m2c-none-") as temp, FixtureServer(state) as fixture:
            tmp = Path(temp)
            proc = subprocess.Popen(
                [BIN, "serve", "--db", str(tmp / "db.sqlite"), "--directory", str(tmp), "--base-url", fixture.base_url, "--model", "fixture/model", "--bun", BUN, "--host", HOST, "--port", "0", "--max-steps", "2", "--tool-policy", "none"],
                cwd=tmp, env=env_for(tmp), stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
            )
            ready = queue.Queue()
            stderr_reader = threading.Thread(target=lambda: proc.stderr.read(), daemon=True)
            stdout_reader = threading.Thread(target=lambda: ready.put(proc.stdout.readline()), daemon=True)
            stdout_reader.start()
            stderr_reader.start()
            connections = []
            try:
                startup = json.loads(ready.get(timeout=75))
                host, port = startup["url"].removeprefix("http://").split(":")
                event_connection = http.client.HTTPConnection(host, int(port), timeout=45)
                connections.append(event_connection)
                event_connection.request("GET", "/experimental/m2/events", headers={"Authorization": "Bearer " + TOKEN})
                events = event_connection.getresponse()
                self.assertEqual(events.status, 200)
                while events.readline().strip():
                    pass

                def command(value):
                    conn = http.client.HTTPConnection(host, int(port), timeout=10)
                    connections.append(conn)
                    conn.request("POST", "/experimental/m2/command", body=json.dumps(value), headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
                    reply = conn.getresponse()
                    result = json.loads(reply.read())
                    self.assertEqual(reply.status, 200)
                    self.assertTrue(result["ok"])
                    conn.close()
                    return result["result"]

                command({"id": "m2c-none-create", "op": "session.create", "sessionID": "m2c-none"})
                command({"id": "m2c-none-prompt", "op": "session.prompt", "sessionID": "m2c-none", "itemID": "m2c-none-item", "text": "Use echo for M2C_TOOL_OK."})
                tool_events = 0
                failure = None
                while failure is None:
                    event_name = b""
                    data = b""
                    while True:
                        record = events.readline()
                        if not record:
                            self.fail("none-policy event stream closed before terminal event")
                        if record.startswith(b"event: "):
                            event_name = record[7:].strip()
                        if record.startswith(b"data: "):
                            data = record[6:].strip()
                        if not record.strip():
                            break
                    if event_name == b"tool.completed":
                        tool_events += 1
                    if event_name == b"execution.failed":
                        failure = json.loads(data)
                self.assertEqual(failure["code"], "PROVIDER_PROTOCOL")
                self.assertEqual(tool_events, 0)
                history = command({"id": "m2c-none-history", "op": "session.history", "sessionID": "m2c-none"})
                self.assertEqual(len([message for message in history["messages"] if message["role"] == "assistant" and message.get("tool_calls")]), 0)
                self.assertEqual(len([message for message in history["messages"] if message["role"] == "tool"]), 0)
                self.assertNotIn("must-not-run", json.dumps(history))
                self.assertEqual(len([record for record in state.records if record[0] == "POST"]), 1)
                request = next(record for record in state.records if record[0] == "POST")
                self.assertEqual(json.loads(request[3])["tool_choice"], "none")
                command({"id": "m2c-none-close", "op": "close"})
                self.assertEqual(proc.wait(timeout=10), 0)
            finally:
                for conn in connections:
                    conn.close()
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
                if proc.stdout:
                    proc.stdout.close()
                if proc.stderr:
                    proc.stderr.close()
                stdout_reader.join(timeout=2)
                stderr_reader.join(timeout=2)

    def test_successful_stream_reports_public_persisted_evidence(self):
        response = sse(
            {"choices": [{"index": 0, "delta": {"content": "M2C café stream evidence"}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            accounting("stop"),
            {"choices": [], "usage": {"prompt_tokens": 8, "completion_tokens": 4}},
        )
        raw = response.encode("utf-8")
        split_at = raw.index("é".encode("utf-8")) + 1
        code, report, _, records = self.run_with_fixture([{"body": raw, "fragments": (raw[:split_at], raw[split_at:])}])
        self.assertNotEqual(code, 0)
        self.assertEqual(report["checks"][0]["name"], "stream")
        self.assertEqual(report["checks"][0]["status"], "pass")
        self.assertEqual(report["checks"][0]["steps"], 1)
        self.assertEqual(report["checks"][1]["status"], "blocked")
        self.assertEqual(report["checks"][1]["reason"], "provider unavailable")
        self.assertEqual(report["checks"][1]["steps"], 1)
        self.assertEqual(len(report["checks"]), 2)
        self.assertEqual(report["requests_attempted"], 2)
        request = next(r for r in records if r[0] == "POST")
        body = json.loads(request[3])
        self.assertEqual(body["model"], report["selected_model"]["id"])
        self.assertIs(body["stream"], True)
        self.assertEqual(body["max_tokens"], 256)
        authorization = next((value for name, value in request[2].items() if name.lower() == "authorization"), "")
        self.assertIn("Bearer " + KEY, authorization)
        self.assertEqual(len([r for r in records if r[0] == "POST"]), 2)
        self.assertFalse(report["native_rust_qualified"])

    def test_stream_only_success_stops_after_one_check_and_request(self):
        response = sse(
            {"choices": [{"index": 0, "delta": {"content": "one check only"}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            accounting("stop"),
        )
        code, report, _, records = self.run_with_fixture([{"body": response}], extra=("--stream-only",))
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["profile"], "stream-only")
        self.assertEqual(len(report["checks"]), 1)
        self.assertEqual(report["checks"][0]["name"], "stream")
        self.assertEqual(report["checks"][0]["status"], "pass")
        self.assertIsNone(report["checks"][0]["native_error_code"])
        self.assertEqual(report["checks"][0]["tool_calls_completed"], 0)
        self.assertEqual(report["requests_attempted"], 1)
        self.assertEqual(len([record for record in records if record[0] == "POST"]), 1)
        self.assertFalse(report["native_rust_qualified"])

    def test_stream_only_protocol_failure_reports_matching_native_code_and_zero_tools(self):
        code, report, _, records = self.run_with_fixture([{"body": b"data: {not-json}\n\n"}], extra=("--stream-only",))
        self.assertNotEqual(code, 0)
        self.assertEqual(report["profile"], "stream-only")
        self.assertEqual(report["status"], "fail")
        self.assertEqual(len(report["checks"]), 1)
        self.assertEqual(report["checks"][0]["reason"], "provider protocol incompatibility")
        self.assertEqual(report["checks"][0]["native_error_code"], "PROVIDER_PROTOCOL")
        self.assertEqual(report["checks"][0]["tool_calls_completed"], 0)
        self.assertEqual(report["requests_attempted"], 1)
        self.assertEqual(len([record for record in records if record[0] == "POST"]), 1)

    def test_stream_only_tool_completion_then_step_limit_reports_one_observed_tool(self):
        response = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-diagnostic-echo", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "M2C_TOOL_OK"})}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            accounting("tool_calls"),
        )
        code, report, _, records = self.run_with_fixture([{"body": response}], extra=("--stream-only",))
        self.assertNotEqual(code, 0)
        self.assertEqual(report["profile"], "stream-only")
        self.assertNotEqual(report["status"], "pass")
        self.assertEqual(len(report["checks"]), 1)
        self.assertEqual(report["checks"][0]["native_error_code"], "LIMIT_EXCEEDED")
        self.assertEqual(report["checks"][0]["tool_calls_completed"], 1)
        self.assertEqual(report["requests_attempted"], 1)
        provider_records = [record for record in records if record[0] == "POST"]
        self.assertEqual(len(provider_records), 1)
        self.assertEqual(json.loads(provider_records[0][3])["tool_choice"], "auto")
        self.assertNotIn("M2C_TOOL_OK", json.dumps(report))

    def test_full_profile_none_stream_policy_rejects_tool_without_completion(self):
        response = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-forbidden-stream-tool", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "must-not-run"})}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            accounting("tool_calls"),
        )
        code, report, _, records = self.run_with_fixture([{"body": response}])
        self.assertNotEqual(code, 0)
        self.assertEqual(len(report["checks"]), 1)
        self.assertEqual(report["checks"][0]["native_error_code"], "PROVIDER_PROTOCOL")
        self.assertEqual(report["checks"][0]["tool_calls_completed"], 0)
        self.assertEqual(report["requests_attempted"], 1)
        self.assertEqual(len([record for record in records if record[0] == "POST"]), 1)
        self.assertFalse(report["native_rust_qualified"])

    def test_accounting_optional_delta_fields_are_accepted(self):
        text = {"choices": [{"index": 0, "delta": {"content": "accounting variants"}, "finish_reason": None}]}
        finish = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
        variants = ({}, {"role": "assistant"}, {"content": None}, {"content": ""}, {"role": "assistant", "content": ""})
        for delta in variants:
            with self.subTest(delta=delta):
                _, report, _, _ = self.run_with_fixture([{"body": sse(text, finish, accounting("stop", delta))}])
                self.assertEqual(report["checks"][0]["status"], "pass")
                self.assertEqual(report["checks"][0]["steps"], 1)

    def test_harness_always_routes_with_selected_prices_as_per_million_caps(self):
        responses = [{"body": sse({"choices": [{"index": 0, "delta": {"content": "step"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})} for _ in range(4)]
        _, report, _, records = self.run_with_fixture(responses)
        requests = [r for r in records if r[0] == "POST"]
        self.assertLessEqual(len(requests), 4)
        self.assertGreater(len(requests), 0)
        expected = {"sort": "price", "require_parameters": True, "allow_fallbacks": False, "max_price": {"prompt": 1, "completion": 2, "request": 0}}
        for request in requests:
            body = json.loads(request[3])
            self.assertEqual(body["max_tokens"], 256)
            self.assertEqual(body.get("provider"), expected)
        self.assertLessEqual(report["requests_attempted"], 4)

    def test_tool_execution_persists_linkage_and_continues_from_result(self):
        first = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-call-1", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "M2C_TOOL_OK"})}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            accounting("tool_calls"),
        )
        second = sse(
            {"choices": [{"index": 0, "delta": {"content": "Echo acknowledged"}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            accounting("stop"),
        )
        code, report, _, records = self.run_with_fixture([
            {"body": sse({"choices": [{"index": 0, "delta": {"content": "stream"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}, accounting("stop"))},
            {"body": first}, {"body": second},
            {"body": b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"cancel opportunity\"},\"finish_reason\":null}]}\n\n", "hold": True},
        ])
        self.assertEqual(code, 0)
        self.assertEqual([c["name"] for c in report["checks"]], ["stream", "tool", "cancel"])
        self.assertEqual(report["profile"], "full")
        self.assertEqual(report["checks"][0]["status"], "pass")
        self.assertEqual(report["checks"][0]["steps"], 1)
        self.assertEqual(report["checks"][1]["status"], "pass")
        self.assertEqual(report["checks"][1]["steps"], 2)
        self.assertEqual(report["checks"][2]["name"], "cancel")
        self.assertEqual(report["checks"][2]["status"], "pass")
        self.assertEqual(report["checks"][2]["steps"], 1)
        self.assertEqual([c["native_error_code"] for c in report["checks"]], [None, None, None])
        self.assertEqual([c["tool_calls_completed"] for c in report["checks"]], [0, 1, 0])
        self.assertEqual(report["status"], "pass")
        post_bodies = [json.loads(r[3]) for r in records if r[0] == "POST"]
        self.assertEqual(len(post_bodies), 4)
        self.assertEqual([body["tool_choice"] for body in post_bodies], ["none", {"type": "function", "function": {"name": "echo"}}, "none", "none"])
        continuation = post_bodies[2]["messages"]
        self.assertTrue(any(m.get("role") == "tool" and m.get("content") == "JS:M2C_TOOL_OK" and m.get("tool_call_id") == "m2c-call-1" for m in continuation))
        self.assertEqual(len([m for m in continuation if m.get("role") == "tool"]), 1)
        self.assertEqual(len([m for m in continuation if m.get("role") == "assistant" and m.get("tool_calls")]), 1)
        self.assertEqual(len([m for m in continuation if m.get("role") == "assistant" and not m.get("tool_calls")]), 0)
        self.assertEqual(report["requests_attempted"], 4)
        self.assertFalse(report["native_rust_qualified"])

    def test_plain_success_claim_does_not_count_as_tool_evidence(self):
        stream = sse({"choices": [{"index": 0, "delta": {"content": "stream"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        claim = sse({"choices": [{"index": 0, "delta": {"content": "I called echo and got JS:M2C_TOOL_OK"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        _, report, _, _ = self.run_with_fixture([{"body": stream}, {"body": claim}])
        self.assertEqual(report["checks"][1]["status"], "fail")
        self.assertEqual(report["checks"][1]["reason"], "provider protocol incompatibility")
        self.assertEqual(report["checks"][1]["native_error_code"], "PROVIDER_PROTOCOL")
        self.assertEqual(report["checks"][1]["tool_calls_completed"], 0)
        self.assertEqual(len(report["checks"]), 2)
        self.assertEqual(report["requests_attempted"], 2)

    def test_echo_once_rejects_a_later_tool_call_before_second_execution(self):
        stream = sse({"choices": [{"index": 0, "delta": {"content": "stream"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}, accounting("stop"))
        first_tool = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-echo-once-1", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "M2C_TOOL_OK"})}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}, accounting("tool_calls"),
        )
        later_tool = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-echo-once-2", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "must-not-run"})}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}, accounting("tool_calls"),
        )
        _, report, _, records = self.run_with_fixture([{"body": stream}, {"body": first_tool}, {"body": later_tool}])
        self.assertEqual(len(report["checks"]), 2)
        self.assertEqual(report["checks"][1]["reason"], "provider protocol incompatibility")
        self.assertEqual(report["checks"][1]["native_error_code"], "PROVIDER_PROTOCOL")
        self.assertEqual(report["checks"][1]["tool_calls_completed"], 1)
        self.assertEqual(report["requests_attempted"], 3)
        self.assertEqual(len([record for record in records if record[0] == "POST"]), 3)
        self.assertNotIn("must-not-run", json.dumps(report))

    def test_invalid_forced_echo_arguments_remain_tool_failed(self):
        stream = sse({"choices": [{"index": 0, "delta": {"content": "stream"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}, accounting("stop"))
        invalid_tool = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-invalid-echo", "type": "function", "function": {"name": "echo", "arguments": "{}"}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}, accounting("tool_calls"),
        )
        _, report, _, records = self.run_with_fixture([{"body": stream}, {"body": invalid_tool}])
        self.assertEqual(len(report["checks"]), 2)
        self.assertEqual(report["checks"][1]["native_error_code"], "TOOL_FAILED")
        self.assertEqual(report["checks"][1]["tool_calls_completed"], 0)
        self.assertEqual(report["requests_attempted"], 2)
        self.assertEqual(len([record for record in records if record[0] == "POST"]), 2)

    def test_tool_marker_without_continuation_does_not_qualify(self):
        stream = sse({"choices": [{"index": 0, "delta": {"content": "stream"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        tool = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-no-continuation", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "M2C_TOOL_OK"})}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
        )
        empty = sse({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        _, report, _, _ = self.run_with_fixture([{"body": stream}, {"body": tool}, {"body": empty}])
        self.assertEqual(report["checks"][1]["status"], "fail")
        self.assertEqual(report["checks"][1]["reason"], "tool evidence missing")

    def test_wrong_echo_marker_does_not_qualify(self):
        stream = sse({"choices": [{"index": 0, "delta": {"content": "stream"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        tool = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-wrong-marker", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "NOT_M2C_TOOL_OK"})}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
        )
        continuation = sse({"choices": [{"index": 0, "delta": {"content": "done"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        _, report, _, _ = self.run_with_fixture([{"body": stream}, {"body": tool}, {"body": continuation}])
        self.assertEqual(report["checks"][1]["status"], "fail")
        self.assertEqual(report["checks"][1]["reason"], "tool evidence missing")

    def test_cancel_check_reports_opportunity_or_blocked_race_without_partial_claim(self):
        responses = [
            {"body": sse({"choices": [{"index": 0, "delta": {"content": "stream"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})},
            {"body": sse({"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-call-2", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "M2C_TOOL_OK"})}}]}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]})},
            {"body": sse({"choices": [{"index": 0, "delta": {"content": "ack"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})},
            {"body": b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"interrupt me\"},\"finish_reason\":null}]}\n\n", "hold": True},
        ]
        _, report, _, records = self.run_with_fixture(responses)
        cancel = report["checks"][-1]
        self.assertEqual(cancel["name"], "cancel")
        self.assertIn(cancel["status"], ("pass", "blocked"))
        if cancel["status"] == "pass":
            self.assertEqual(cancel["steps"], 1)
        else:
            self.assertEqual(cancel["reason"], "cancellation opportunity unavailable")
        self.assertLessEqual(len([r for r in records if r[0] == "POST"]), 4)

    def test_cancel_completion_race_without_text_opportunity_is_blocked(self):
        stream = sse({"choices": [{"index": 0, "delta": {"content": "stream"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        tool = sse(
            {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "m2c-race-tool", "type": "function", "function": {"name": "echo", "arguments": json.dumps({"text": "M2C_TOOL_OK"})}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
        )
        continuation = sse({"choices": [{"index": 0, "delta": {"content": "ack"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        cancel = sse({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        _, report, _, records = self.run_with_fixture([{"body": stream}, {"body": tool}, {"body": continuation}, {"body": cancel}])
        self.assertEqual(report["checks"][-1]["status"], "blocked")
        self.assertEqual(report["checks"][-1]["reason"], "cancellation opportunity unavailable")
        self.assertEqual(len([r for r in records if r[0] == "POST"]), 4)

    def test_provider_failure_stops_later_checks_and_redacts_hostile_body(self):
        code, report, _, records = self.run_with_fixture([{"status": 503, "body": b"fixture-hostile-provider-error"}])
        self.assertNotEqual(code, 0)
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["checks"][0]["status"], "blocked")
        self.assertEqual(report["checks"][0]["reason"], "provider unavailable")
        self.assertEqual(report["checks"][0]["native_error_code"], "PROVIDER_FAILED")
        self.assertEqual(report["checks"][0]["tool_calls_completed"], 0)
        self.assertEqual(report["requests_attempted"], 1)
        self.assertEqual(len([r for r in records if r[0] == "POST"]), 1)

    def test_http500_on_tool_check_stops_before_cancel(self):
        stream = sse({"choices": [{"index": 0, "delta": {"content": "stream"}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        code, report, _, records = self.run_with_fixture([{"body": stream}, {"status": 500, "body": b"fixture-hostile-provider-error"}])
        self.assertNotEqual(code, 0)
        self.assertEqual(report["checks"][0]["status"], "pass")
        self.assertEqual(report["checks"][0]["steps"], 1)
        self.assertEqual(report["checks"][1]["status"], "blocked")
        self.assertEqual(report["checks"][1]["reason"], "provider unavailable")
        self.assertEqual(report["checks"][1]["native_error_code"], "PROVIDER_FAILED")
        self.assertEqual(report["checks"][1]["tool_calls_completed"], 0)
        self.assertEqual(len(report["checks"]), 2)
        self.assertEqual(report["requests_attempted"], 2)
        self.assertEqual(len([r for r in records if r[0] == "POST"]), 2)

    def test_malformed_or_incomplete_sse_is_protocol_failure(self):
        for body in (b"data: {not-json}\n\n", b"data: {\"choices\":[]}\n\n"):
            with self.subTest(body=body):
                _, report, _, records = self.run_with_fixture([{"body": body}])
                self.assertEqual(report["checks"][0]["reason"], "provider protocol incompatibility")
                self.assertEqual(len([r for r in records if r[0] == "POST"]), 1)

    def test_invalid_accounting_frames_fail_protocol_and_stop_profile(self):
        text = {"choices": [{"index": 0, "delta": {"content": "accounting prefix"}, "finish_reason": None}]}
        finish = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
        prefix = sse_frames(text, finish)
        valid = accounting("stop")
        invalid = [
            ("extra text", {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "unexpected"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 8}}),
            ("tool calls", {"choices": [{"index": 0, "delta": {"tool_calls": []}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 8}}),
            ("unknown output", {"choices": [{"index": 0, "delta": {"refusal": "no"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 8}}),
            ("wrong role", {"choices": [{"index": 0, "delta": {"role": "user"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 8}}),
            ("changed finish", {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 8}}),
            ("wrong choice index", {"choices": [{"index": 1, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 8}}),
            ("multiple choices", {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}, {"index": 1, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 8}}),
            ("missing usage", {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
            ("empty usage", {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {}}),
            ("nonobject usage", {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": []}),
            ("bad native finish metadata", {**valid, "choices": [{**valid["choices"][0], "native_finish_reason": 7}]}),
            ("error payload", {**valid, "error": {"message": "fixture-hostile-provider-error"}}),
            ("duplicate accounting", (valid, valid)),
            ("malformed frame", "data: {not-json}\n\n"),
            ("post-DONE data", (valid, "post-done")),
        ]
        for name, value in invalid:
            with self.subTest(name=name):
                if name == "malformed frame":
                    body = prefix + value + "data: [DONE]\n\n"
                elif name == "post-DONE data":
                    post_done = {"choices": [{"index": 0, "delta": {"content": "late"}, "finish_reason": None}]}
                    body = prefix + sse_frames(value[0]) + "data: [DONE]\n\n" + sse_frames(post_done)
                elif name == "duplicate accounting":
                    body = prefix + sse_frames(*value) + "data: [DONE]\n\n"
                elif isinstance(value, tuple):
                    body = prefix + sse_frames(*value) + "data: [DONE]\n\n"
                else:
                    body = prefix + sse_frames(value) + "data: [DONE]\n\n"
                code, report, _, records = self.run_with_fixture([{"body": body}])
                self.assertNotEqual(code, 0)
                self.assertEqual(report["checks"][0]["status"], "fail")
                self.assertEqual(report["checks"][0]["reason"], "provider protocol incompatibility")
                self.assertEqual(len(report["checks"]), 1)
                self.assertEqual(report["requests_attempted"], 1)
                self.assertEqual(len([r for r in records if r[0] == "POST"]), 1)

    def test_provider_deadline_stops_later_checks_without_retry(self):
        held = sse(
            {"choices": [{"index": 0, "delta": {"content": "deadline wait"}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            accounting("stop"),
        ).encode()
        state = FixtureState(responses=[{"hold": True, "hold_seconds": 55, "body": held}])
        with FixtureServer(state) as fixture:
            code, stdout, _ = self.invoke(["--run", "--fixture-base-url", fixture.base_url], timeout=180)
        report = json.loads(stdout)
        self.assertNotEqual(code, 0)
        self.assertIn(report["stop_reason"], ("request deadline exceeded", "global deadline exceeded"))
        self.assertIsNotNone(state.first_post_at)
        self.assertLessEqual(time.monotonic() - state.first_post_at, 57)
        self.assertEqual(len([r for r in state.records if r[0] == "POST"]), 1)
        self.assertEqual(len(report["checks"]), 1)

    def test_lost_final_execution_accounting_is_null_and_stops_profile(self):
        with tempfile.TemporaryDirectory(prefix="m2c-loss-") as temp:
            temp_path = Path(temp)
            pid_file = temp_path / "owned-cli.pid"
            wrapper = temp_path / "record-pid-exec.sh"
            wrapper.write_text("#!/bin/sh\nprintf '%s\\n' \"$$\" > " + shlex.quote(str(pid_file)) + "\nexec " + shlex.quote(BIN) + " \"$@\"\n")
            wrapper.chmod(0o755)
            state = FixtureState(kill_pid_file=pid_file)
            with FixtureServer(state) as fixture:
                code, stdout, _ = self.invoke(
                    ["--run", "--fixture-base-url", fixture.base_url],
                    timeout=60,
                    rust_bin=str(wrapper),
                )
            report = json.loads(stdout)
        self.assertNotEqual(code, 0)
        self.assertEqual(report["status"], "blocked", json.dumps({"status": report["status"], "stop_reason": report["stop_reason"], "requests_attempted": report["requests_attempted"], "checks": report["checks"]}))
        self.assertIsNone(report["requests_attempted"])
        self.assertEqual(len(report["checks"]), 1)
        self.assertIsNone(report["checks"][0]["steps"])
        self.assertEqual(report["checks"][0]["reason"], "request accounting unconfirmed")
        self.assertFalse(report["native_rust_qualified"])
        self.assertFalse(report["full_m2_qualified"])

    def test_no_partial_output_is_claimed_as_persisted_success(self):
        _, report, _, records = self.run_with_fixture([{"body": b"data: {\"choices\":[{\"index\":0,\"delta\":{\"content\":\"partial\"},\"finish_reason\":null}]}\n\n"}])
        self.assertIn(report["checks"][0]["status"], ("fail", "blocked"))
        self.assertIn(report["checks"][0]["reason"], ("provider protocol incompatibility", "request deadline exceeded", "native execution failed"))
        self.assertEqual(len([r for r in records if r[0] == "POST"]), 1)

    def test_report_schema_and_nullable_accounting_fields(self):
        _, report, _, _ = self.run_with_fixture([{"status": 500, "body": b"unavailable"}])
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["mode"], "run")
        for key in ("selected_model", "catalog_url", "selection_criterion", "pricing_per_million", "requests_attempted", "profile", "checks", "stop_reason", "native_rust_qualified", "full_m2_qualified", "sdk_used"):
            self.assertIn(key, report)
        self.assertEqual(report["profile"], "full")
        self.assertIn("native_error_code", report["checks"][0])
        self.assertIn("tool_calls_completed", report["checks"][0])
        self.assertFalse(report["full_m2_qualified"])
        self.assertFalse(report["sdk_used"])
        self.assertIsInstance(report["requests_attempted"], (int, type(None)))


if __name__ == "__main__":
    unittest.main()
