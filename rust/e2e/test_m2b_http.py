"""Black-box tests for the experimental M2B loopback HTTP transport."""

import http.client
import json
import os
import signal
import queue
import re
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


TOKEN = "m2b_test_token_0123456789_ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class Provider:
    """Deterministic local OpenAI-compatible streaming provider."""

    def __init__(self):
        self.requests = queue.Queue()
        self.delay = 0
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args):
                pass

            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(size))
                owner.requests.put(payload)
                if owner.delay:
                    time.sleep(owner.delay)
                tool_calls = any(message.get("role") == "tool" for message in payload["messages"])
                if not tool_calls:
                    events = [
                        {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "call_echo", "type": "function", "function": {"name": "echo", "arguments": "{\"text\":\"hello\"}"}}]}, "finish_reason": None}]},
                        {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
                    ]
                else:
                    events = [
                        {"choices": [{"index": 0, "delta": {"content": "JS:hello"}, "finish_reason": None}]},
                        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                    ]
                body = b"".join(b"data: " + json.dumps(event).encode() + b"\n\n" for event in events) + b"data: [DONE]\n\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class JSONLReader:
    """Queue-backed line reader that avoids mixing select and buffered IO."""

    def __init__(self, stream):
        self.lines = queue.Queue()
        self.thread = threading.Thread(target=self._read, args=(stream,), daemon=True)
        self.thread.start()

    def _read(self, stream):
        for line in iter(stream.readline, b""):
            self.lines.put(line)
        self.lines.put(None)

    def next(self, timeout=8):
        line = self.lines.get(timeout=timeout)
        if line is None:
            raise EOFError("process stdout closed")
        return json.loads(line)


class SSEReader:
    def __init__(self, response, connection):
        self.response = response
        self.connection = connection
        self.buffer = b""
        self.last_id = None

    def next(self, timeout=5):
        deadline = time.monotonic() + timeout
        while True:
            marker = self.buffer.find(b"\n\n")
            if marker >= 0:
                raw, self.buffer = self.buffer[:marker], self.buffer[marker + 2:]
                event, data = "message", []
                self.last_id = None
                for line in raw.decode("utf-8").replace("\r", "").split("\n"):
                    if line.startswith(":") or not line:
                        continue
                    if line.startswith("event:"):
                        event = line[6:].strip()
                    if line.startswith("id:"):
                        self.last_id = line[3:].strip()
                    if line.startswith("data:"):
                        data.append(line[5:].lstrip())
                if not data:
                    continue
                return event, json.loads("\n".join(data))
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("SSE frame timed out")
            self.connection.sock.settimeout(remaining)
            chunk = self.response.read1(4096)
            if not chunk:
                raise EOFError("SSE stream closed")
            self.buffer += chunk


class Server:
    def __init__(self, testcase, provider=None, extra=()):
        self.testcase = testcase
        self.temp = tempfile.TemporaryDirectory(prefix="m2b-")
        self.root = Path(self.temp.name)
        self.directory = self.root / "project"
        self.directory.mkdir()
        self.db = self.root / "state.sqlite"
        self.provider = provider or Provider()
        env = os.environ.copy()
        env.update({
            "OPENCODE_RUST_BIN": os.environ.get("OPENCODE_RUST_BIN", "/home/btnt51/ai/opencode/rust/target/release/opencode-rust"),
            "OPENCODE_BUN": os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"),
            "OPENCODE_BRIDGE_HOST": os.environ.get("OPENCODE_BRIDGE_HOST", "/home/btnt51/ai/opencode/rust/bridge-host/main.ts"),
            "OPENCODE_RUST_HTTP_TOKEN": TOKEN,
        })
        self.env = env
        self.command = [env["OPENCODE_RUST_BIN"], "serve", "--db", str(self.db), "--directory", str(self.directory), "--base-url", self.provider.url, "--model", "m2b-test", "--bun", env["OPENCODE_BUN"], "--host", env["OPENCODE_BRIDGE_HOST"], "--port", "0", *extra]
        self.process = subprocess.Popen(self.command, cwd=self.root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.stdout = JSONLReader(self.process.stdout)
        self.ready = self.stdout.next(70)
        self.port = int(re.fullmatch(r"http://127\.0\.0\.1:(\d+)", self.ready["url"]).group(1))
        self.connections = []

    def request(self, method="POST", path="/experimental/m2/command", payload=None, token=TOKEN, headers=None, raw=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=6)
        self.connections.append(conn)
        request_headers = {"Authorization": f"Bearer {token}"}
        if payload is not None:
            request_headers["Content-Type"] = "application/json"
        request_headers.update(headers or {})
        body = raw if raw is not None else (json.dumps(payload).encode() if payload is not None else None)
        conn.request(method, path, body=body, headers=request_headers)
        response = conn.getresponse()
        data = response.read()
        headers = dict(response.getheaders())
        content_type = response.getheader("Content-Type", "")
        conn.close()
        return response.status, headers, json.loads(data) if data and "application/json" in content_type else data

    def command_request(self, operation, ident="req", **fields):
        status, headers, body = self.request(payload={"id": ident, "op": operation, **fields})
        return status, headers, body

    def subscribe(self, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=6)
        self.connections.append(conn)
        request_headers = {"Authorization": f"Bearer {TOKEN}", "Accept": "text/event-stream"}
        request_headers.update(headers or {})
        conn.request("GET", "/experimental/m2/events", headers=request_headers)
        response = conn.getresponse()
        return conn, response, SSEReader(response, conn)

    def stop(self):
        for conn in self.connections:
            try:
                conn.close()
            except OSError:
                pass
        if self.process.poll() is None:
            self.process.terminate()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        self.stdout.thread.join(timeout=1)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream and not stream.closed:
                stream.close()
        self.provider.close()
        self.temp.cleanup()

    def restart(self):
        for conn in self.connections:
            try:
                conn.close()
            except OSError:
                pass
        self.connections.clear()
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=5)
        self.stdout.thread.join(timeout=1)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream and not stream.closed:
                stream.close()
        self.process = subprocess.Popen(self.command, cwd=self.root, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.stdout = JSONLReader(self.process.stdout)
        self.ready = self.stdout.next(70)
        self.port = int(re.fullmatch(r"http://127\.0\.0\.1:(\d+)", self.ready["url"]).group(1))


class ResponseDropProxy:
    """Forwards a command response upstream, records it, and drops it downstream."""

    def __init__(self, target_port):
        self.observed = queue.Queue()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)
                upstream = http.client.HTTPConnection("127.0.0.1", target_port, timeout=6)
                headers = {key: value for key, value in self.headers.items()
                           if key.lower() not in ("host", "connection", "content-length", "transfer-encoding")}
                try:
                    upstream.request("POST", self.path, body=body, headers=headers)
                    response = upstream.getresponse()
                    payload = response.read()
                    owner.observed.put((response.status, json.loads(payload)))
                finally:
                    upstream.close()
                self.close_connection = True
                self.connection.shutdown(socket.SHUT_WR)

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_port

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class M2BHTTPTests(unittest.TestCase):
    def setUp(self):
        self.server = Server(self)

    def tearDown(self):
        self.server.stop()

    def test_readiness_and_ignored_stdin(self):
        self.assertEqual(self.server.ready, {"event": "ready", "protocol": "m2b/2", "url": f"http://127.0.0.1:{self.server.port}"})
        self.server.process.stdin.write(b"ignored input\n")
        self.server.process.stdin.flush()
        status, _, result = self.server.command_request("session.create", sessionID="s")
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])

    def test_authentication_precedes_routes_and_body(self):
        cases = ((None, False), ("wrong", False), (TOKEN, True))
        for token, duplicate in cases:
            conn = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=6)
            self.server.connections.append(conn)
            conn.putrequest("POST", "/unknown")
            if token is not None:
                conn.putheader("Authorization", f"Bearer {token}")
            if duplicate:
                conn.putheader("Authorization", f"Bearer {token}")
            conn.putheader("Content-Length", "8")
            conn.endheaders(b"not json")
            response = conn.getresponse()
            data = response.read()
            result = json.loads(data)
            self.assertEqual(response.status, 401)
            self.assertEqual(response.getheader("WWW-Authenticate"), "Bearer")
            self.assertEqual(result, {"id": None, "ok": False, "error": {"code": "UNAUTHORIZED", "message": "UNAUTHORIZED"}})

    def test_http_route_method_query_origin_and_media_contract(self):
        for path, expected in (("/api/session", 404), ("/experimental/m2/command?x=1", 400)):
            status, _, _ = self.server.request("GET", path)
            self.assertEqual(status, expected)
        status, headers, _ = self.server.request("GET", "/experimental/m2/command")
        self.assertEqual(status, 405)
        self.assertTrue(any(name.lower() == "allow" for name in headers))
        status, _, result = self.server.request(payload={"id": "x", "op": "close"}, headers={"Content-Type": "text/plain"})
        self.assertEqual(status, 415)
        self.assertEqual(result["error"]["code"], "UNSUPPORTED_MEDIA_TYPE")
        for content_type in ("application /json", "application/json;char set=utf-8"):
            status, _, result = self.server.request(payload={"id": "bad-media", "op": "session.create", "sessionID": "bad_media"}, headers={"Content-Type": content_type})
            self.assertEqual(status, 415)
            self.assertEqual(result["error"]["code"], "UNSUPPORTED_MEDIA_TYPE")
            self.assertEqual(self.server.command_request("session.history", sessionID="bad_media")[0], 404)
        status, _, result = self.server.request(payload={"id": "charset", "op": "session.create", "sessionID": "charset"}, headers={"Content-Type": "Application/JSON; charset=utf-8"})
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])
        status, headers, _ = self.server.request("GET", "/experimental/m2/events", headers={"Origin": "https://example.invalid"})
        self.assertEqual(status, 403)
        self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_sse_execution_history_and_echo_continuation(self):
        self.assertEqual(self.server.command_request("session.create", sessionID="s")[0], 200)
        conn, response, reader = self.server.subscribe()
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader("Content-Type"), "text/event-stream")
        self.assertEqual(response.getheader("Cache-Control"), "no-cache")
        self.assertEqual(reader.next(), ("connected", {"protocol": "m2b/2"}))
        self.assertIsNone(reader.last_id)
        status, _, reply = self.server.command_request("session.prompt", sessionID="s", itemID="i", text="hello")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        observed = []
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            item = reader.next(deadline - time.monotonic())
            observed.append(item)
            self.assertEqual(item[1].get("event"), item[0])
            self.assertEqual(item[1].get("sessionID"), "s")
            if item[0] not in ("execution.period.started", "execution.period.settled"):
                self.assertEqual(item[1].get("itemID"), "i")
            self.assertIsNone(reader.last_id)
            if item[0] == "execution.period.settled":
                break
        events = {name: [payload for event_name, payload in observed if event_name == name] for name in {
            "execution.period.started", "inbox.promoted", "execution.started", "tool.completed",
            "text.delta", "execution.completed", "execution.period.settled",
        }}
        self.assertEqual({name: len(payloads) for name, payloads in events.items()}, {
            "execution.period.started": 1, "inbox.promoted": 1, "execution.started": 1,
            "tool.completed": 1, "text.delta": 1, "execution.completed": 1,
            "execution.period.settled": 1,
        })
        self.assertEqual(len(observed), 7)
        period_started = events["execution.period.started"][0]
        period_id = period_started["periodID"]
        self.assertTrue(period_id)
        self.assertEqual(period_started, {"event": "execution.period.started", "sessionID": "s", "periodID": period_id})
        promotion = events["inbox.promoted"][0]
        started = events["execution.started"][0]
        tool = events["tool.completed"][0]
        text = events["text.delta"][0]
        completed = events["execution.completed"][0]
        settled = events["execution.period.settled"][0]
        self.assertEqual(promotion, {"event": "inbox.promoted", "sessionID": "s", "itemID": "i", "itemIDs": ["i"], "afterStep": 0, "periodID": period_id})
        for payload in (promotion, started, tool, text, completed):
            self.assertEqual(payload["periodID"], period_id)
        self.assertEqual(started, {"event": "execution.started", "sessionID": "s", "itemID": "i", "periodID": period_id})
        self.assertEqual(tool, {"event": "tool.completed", "sessionID": "s", "itemID": "i", "step": 1, "callID": "call_echo", "name": "echo", "content": "JS:hello", "periodID": period_id})
        self.assertEqual(text, {"event": "text.delta", "sessionID": "s", "itemID": "i", "step": 2, "content": "JS:hello", "periodID": period_id})
        self.assertEqual(completed, {"event": "execution.completed", "sessionID": "s", "itemID": "i", "steps": 2, "periodID": period_id})
        self.assertEqual(settled, {"event": "execution.period.settled", "sessionID": "s", "periodID": period_id, "outcome": "succeeded", "code": None, "reason": None})
        def event_position(name, identity):
            return next(index for index, (event_name, payload) in enumerate(observed)
                        if event_name == name and all(payload.get(key) == value for key, value in identity.items()))

        period_start_position = event_position("execution.period.started", {"sessionID": "s", "periodID": period_id})
        root_start_position = event_position("execution.started", {"sessionID": "s", "itemID": "i", "periodID": period_id})
        initial_promotion_position = event_position("inbox.promoted", {"sessionID": "s", "itemID": "i", "periodID": period_id, "afterStep": 0})
        tool_position = event_position("tool.completed", {"sessionID": "s", "itemID": "i", "periodID": period_id, "step": 1, "callID": "call_echo"})
        text_position = event_position("text.delta", {"sessionID": "s", "itemID": "i", "periodID": period_id, "step": 2})
        completion_position = event_position("execution.completed", {"sessionID": "s", "itemID": "i", "periodID": period_id, "steps": 2})
        settlement_position = event_position("execution.period.settled", {"sessionID": "s", "periodID": period_id})
        self.assertLess(period_start_position, root_start_position)
        self.assertLess(period_start_position, initial_promotion_position)
        self.assertLess(root_start_position, tool_position)
        self.assertLess(initial_promotion_position, tool_position)
        self.assertLess(tool_position, text_position)
        self.assertLess(text_position, completion_position)
        self.assertLess(tool_position, completion_position)
        self.assertLess(completion_position, settlement_position)
        with self.assertRaises(TimeoutError):
            reader.next(1.2)
        history = self.server.command_request("session.history", sessionID="s")[2]["result"]
        self.assertEqual(history["messages"][0]["content"], "hello")
        self.assertEqual(history["messages"][-1]["content"], "JS:hello")
        self.assertEqual(self.server.provider.requests.qsize(), 2)
        conn.close()

    def test_admit_only_duplicate_retry_and_history(self):
        self.server.command_request("session.create", sessionID="s")
        status, _, first = self.server.command_request("session.prompt", sessionID="s", itemID="i", text="first", resume=False)
        self.assertEqual(status, 200)
        self.assertTrue(first["ok"])
        self.assertEqual(self.server.provider.requests.qsize(), 0)
        status, _, retried = self.server.request(payload={"id": "retry", "op": "session.prompt", "sessionID": "s", "itemID": "i", "text": None, "resume": "ignored"})
        self.assertEqual(status, 200)
        self.assertEqual(retried["id"], "retry")
        self.assertTrue(retried["ok"])
        history = self.server.command_request("session.history", sessionID="s")[2]["result"]
        self.assertEqual(history["inbox"], [{"itemID": "i", "text": "first"}])
        self.server.command_request("session.resume", sessionID="s")
        provider_request = self.server.provider.requests.get(timeout=5)
        self.assertEqual([message["content"] for message in provider_request["messages"] if message.get("role") == "user"], ["first"])

    def test_same_transport_id_requests_are_independent(self):
        for session in ("left", "right"):
            self.server.command_request("session.create", sessionID=session)
        outcomes = queue.Queue()

        def submit(session):
            outcomes.put((session, self.server.command_request("session.prompt", ident="same", sessionID=session, itemID="item_" + session, text=session, resume=False)))

        threads = [threading.Thread(target=submit, args=(session,)) for session in ("left", "right")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
        received = [outcomes.get(timeout=1), outcomes.get(timeout=1)]
        self.assertEqual({session for session, _ in received}, {"left", "right"})
        self.assertTrue(all(status == 200 and reply["ok"] for _, (status, _, reply) in received))
        for session in ("left", "right"):
            history = self.server.command_request("session.history", sessionID=session)[2]["result"]
            self.assertEqual(history["inbox"][0]["text"], session)

    def test_subscriber_capacity_releases_after_disconnect(self):
        subscribers = [self.server.subscribe() for _ in range(4)]
        for _, response, reader in subscribers:
            self.assertEqual(response.status, 200)
            self.assertEqual(reader.next(), ("connected", {"protocol": "m2b/2"}))
        conn = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=6)
        self.server.connections.append(conn)
        conn.request("GET", "/experimental/m2/events", headers={"Authorization": f"Bearer {TOKEN}"})
        response = conn.getresponse()
        self.assertEqual(response.status, 503)
        response.read()
        subscribers[0][0].close()
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            probe = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=6)
            self.server.connections.append(probe)
            probe.request("GET", "/experimental/m2/events", headers={"Authorization": f"Bearer {TOKEN}"})
            candidate = probe.getresponse()
            if candidate.status == 200:
                self.assertEqual(SSEReader(candidate, probe).next(), ("connected", {"protocol": "m2b/2"}))
                probe.close()
                break
            candidate.read()
            probe.close()
            time.sleep(0.05)
        else:
            self.fail("subscriber slot was not released after disconnect")
        for subscriber, _, _ in subscribers[1:]:
            subscriber.close()

    def test_event_query_rejections_and_unknown_session_envelope(self):
        status, _, result = self.server.request("GET", "/experimental/m2/events", headers={"Last-Event-ID": "1"})
        self.assertEqual(status, 400)
        self.assertEqual(result["error"]["code"], "INVALID_REQUEST")
        status, _, result = self.server.command_request("session.history", sessionID="missing")
        self.assertEqual(status, 404)
        self.assertFalse(result["ok"])

    def test_invalid_launch_configurations_and_bind_conflict(self):
        for token in (None, "invalid token with spaces"):
            env = self.server.env.copy()
            if token is None:
                env.pop("OPENCODE_RUST_HTTP_TOKEN", None)
            else:
                env["OPENCODE_RUST_HTTP_TOKEN"] = token
            process = subprocess.run(self.server.command, cwd=self.server.root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8)
            self.assertEqual(process.returncode, 2)
            self.assertEqual(process.stdout, b"")
            self.assertNotIn(TOKEN.encode(), process.stderr)
        variants = (
            ["--port", "65536"],
            ["--port", "1x"],
            ["--unknown", "x"],
            ["--port"],
            ["--port", "1", "--port", "2"],
        )
        for extra in variants:
            process = subprocess.run(self.server.command[:-2] + extra, cwd=self.server.root, env=self.server.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8)
            self.assertEqual(process.returncode, 2)
            self.assertEqual(process.stdout, b"")
            self.assertNotIn(TOKEN.encode(), process.stderr)

        occupied = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        occupied.bind(("127.0.0.1", 0))
        occupied.listen()
        port = occupied.getsockname()[1]
        command = self.server.command[:-2] + ["--port", str(port)]
        command[command.index("--db") + 1] = str(self.server.root / "bind-conflict.sqlite")
        process = subprocess.run(command, cwd=self.server.root, env=self.server.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8)
        occupied.close()
        self.assertEqual(process.returncode, 1)
        self.assertEqual(process.stdout, b"")
        self.assertNotIn(TOKEN.encode(), process.stderr)

    def test_chunked_and_malformed_http_request_recovery(self):
        conn = socket.create_connection(("127.0.0.1", self.server.port), timeout=6)
        conn.sendall(("POST /experimental/m2/command HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer " + TOKEN + "\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n").encode())
        body = json.dumps({"id": "chunk", "op": "session.create", "sessionID": "chunked"}).encode()
        conn.sendall(f"{len(body):X}\r\n".encode() + body + b"\r\n0\r\n\r\n")
        response = http.client.HTTPResponse(conn)
        response.begin()
        data = json.loads(response.read())
        self.assertEqual(response.status, 200)
        self.assertTrue(data["ok"])
        conn.close()

        malformed = socket.create_connection(("127.0.0.1", self.server.port), timeout=6)
        malformed.sendall(b"POST /experimental/m2/command HTTP/1.1\r\nBroken Header\r\n\r\n")
        malformed.settimeout(3)
        try:
            response_data = malformed.recv(2048)
            self.assertTrue(not response_data or response_data.startswith(b"HTTP/1.1 400"))
        finally:
            malformed.close()
        status, _, history = self.server.command_request("session.history", sessionID="chunked")
        self.assertEqual(status, 200)
        self.assertEqual(history["result"]["messages"], [])

    def test_oversized_and_slow_incomplete_requests_do_not_admit(self):
        status, _, result = self.server.request(raw=b"x" * (1024 * 1024 + 1), headers={"Content-Type": "application/json", "Content-Length": str(1024 * 1024 + 1)})
        self.assertEqual(status, 413)
        self.assertEqual(result["error"]["code"], "LIMIT_EXCEEDED")

        slow_headers = socket.create_connection(("127.0.0.1", self.server.port), timeout=8)
        slow_headers.sendall(b"POST /experimental/m2/command HTTP/1.1\r\nHost: 127.0.0.1\r\n")
        time.sleep(5.1)
        slow_headers.settimeout(0.5)
        try:
            header_result = slow_headers.recv(2048)
            self.assertTrue(not header_result or header_result.startswith(b"HTTP/1.1 408"))
        except ConnectionError:
            pass
        except socket.timeout:
            self.fail("slow header connection remained open past its deadline")
        finally:
            slow_headers.close()

        slow_body = socket.create_connection(("127.0.0.1", self.server.port), timeout=8)
        slow_body.sendall(("POST /experimental/m2/command HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer " + TOKEN + "\r\nContent-Type: application/json\r\nContent-Length: 80\r\n\r\n{}").encode())
        time.sleep(5.1)
        slow_body.settimeout(0.5)
        try:
            body_result = slow_body.recv(2048)
            self.assertTrue(not body_result or body_result.startswith(b"HTTP/1.1 408"))
        except ConnectionError:
            pass
        except socket.timeout:
            self.fail("slow body connection remained open past its deadline")
        finally:
            slow_body.close()
        status, _, history = self.server.command_request("session.history", sessionID="not_admitted")
        self.assertEqual(status, 404)
        self.assertEqual(history["error"]["code"], "NOT_FOUND")

    def test_global_busy_disconnect_retry_and_explicit_interrupt(self):
        self.server.command_request("session.create", sessionID="other")
        self.server.command_request("session.create", sessionID="s")
        self.server.provider.delay = 0.4
        conn, _, reader = self.server.subscribe()
        reader.next()
        self.server.command_request("session.prompt", sessionID="s", itemID="i", text="hello")
        events = []
        while "execution.started" not in [name for name, _ in events]:
            events.append(reader.next())
        status, _, admitted = self.server.command_request("session.prompt", sessionID="other", itemID="other_item", text="x")
        self.assertEqual(status, 200)
        self.assertTrue(admitted["ok"])
        queued_status, _, active = self.server.command_request("session.execution.isActive", sessionID="other")
        self.assertEqual(queued_status, 200)
        self.assertTrue(active["result"])
        conn.close()
        retry_status, _, retry = self.server.request(payload={"id": "retry", "op": "session.prompt", "sessionID": "s", "itemID": "i", "text": None})
        self.assertEqual(retry_status, 200)
        self.assertTrue(retry["ok"])
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            terminal = self.server.command_request("session.history", sessionID="s")[2]["result"]["lastExecution"]
            if terminal["status"] != "running":
                break
            time.sleep(0.05)
        self.assertIn(terminal["status"], ("completed", "interrupted", "failed"))
        self.server.command_request("session.awaitIdle", sessionID="s")
        self.server.command_request("session.awaitIdle", sessionID="other")
        self.assertEqual(self.server.command_request("session.history", sessionID="other")[2]["result"]["messages"][0]["content"], "x")

        self.server.command_request("session.create", sessionID="idle")
        status, _, interrupted = self.server.command_request("session.interrupt", sessionID="idle")
        self.assertEqual(status, 200)
        self.assertTrue(interrupted["ok"])

        self.server.command_request("session.prompt", sessionID="other", itemID="active", text="hello")
        self.server.provider.requests.get(timeout=4)
        status, _, interrupted = self.server.command_request("session.interrupt", sessionID="other")
        self.assertEqual(status, 200)
        self.assertTrue(interrupted["ok"])
        self.server.command_request("session.awaitIdle", sessionID="other")

    def test_lost_post_response_can_be_reconciled_by_item_retry(self):
        self.server.command_request("session.create", sessionID="lost")
        body = json.dumps({"id": "lost-response", "op": "session.prompt", "sessionID": "lost", "itemID": "item", "text": "persist me", "resume": False}).encode()
        proxy = ResponseDropProxy(self.server.port)
        conn = http.client.HTTPConnection("127.0.0.1", proxy.port, timeout=5)
        try:
            conn.request("POST", "/experimental/m2/command", body=body,
                         headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
            with self.assertRaises(http.client.RemoteDisconnected):
                conn.getresponse()
            upstream_status, upstream_reply = proxy.observed.get(timeout=6)
            self.assertEqual(upstream_status, 200)
            self.assertEqual(upstream_reply["id"], "lost-response")
            self.assertTrue(upstream_reply["ok"])
            self.assertEqual(upstream_reply["result"], {"sessionID": "lost", "itemID": "item"})
        finally:
            conn.close()
            proxy.close()

        status, _, history = self.server.command_request("session.history", sessionID="lost")
        self.assertEqual(status, 200)
        self.assertEqual(history["result"]["inbox"], [{"itemID": "item", "text": "persist me"}])
        self.assertIsNone(history["result"]["lastExecution"])
        status, _, retry = self.server.request(payload={"id": "new-request-id", "op": "session.prompt", "sessionID": "lost", "itemID": "item", "text": None, "resume": "ignored"})
        self.assertEqual(status, 200)
        self.assertTrue(retry["ok"])
        self.assertEqual(retry["result"], {"sessionID": "lost", "itemID": "item"})
        history = self.server.command_request("session.history", sessionID="lost")[2]["result"]
        self.assertEqual(history["inbox"], [{"itemID": "item", "text": "persist me"}])
        self.assertEqual(self.server.provider.requests.qsize(), 0)

    def test_exact_body_limit_same_item_retries_preserve_first_admission(self):
        self.server.command_request("session.create", sessionID="s")
        status, _, first = self.server.command_request("session.prompt", sessionID="s", itemID="i", text="original", resume=False)
        self.assertEqual(status, 200)
        self.assertTrue(first["ok"])

        prefix = b'{"id":0,"op":"session.prompt","sessionID":"s","itemID":"i","text":"'
        suffix = b'","resume":true}'
        replacement = b"x" * (1024 * 1024 - len(prefix) - len(suffix))
        exact = prefix + replacement + suffix
        self.assertEqual(len(exact), 1024 * 1024)
        status, _, retry = self.server.request(raw=exact, headers={"Content-Type": "application/json", "Content-Length": str(len(exact))})
        self.assertEqual(status, 200)
        self.assertTrue(retry["ok"])
        history = self.server.command_request("session.history", sessionID="s")[2]["result"]
        self.assertEqual(history["inbox"], [{"itemID": "i", "text": "original"}])
        self.assertEqual(self.server.provider.requests.qsize(), 0)

        malformed_prefix = b'{"id":0,"op":"session.prompt","sessionID":"s","itemID":"i","text":null,"resume":"invalid"}'
        malformed = malformed_prefix + b" " * (1024 * 1024 - len(malformed_prefix))
        self.assertEqual(len(malformed), 1024 * 1024)
        status, _, retry = self.server.request(raw=malformed, headers={"Content-Type": "application/json", "Content-Length": str(len(malformed))})
        self.assertEqual(status, 200)
        self.assertTrue(retry["ok"])
        history = self.server.command_request("session.history", sessionID="s")[2]["result"]
        self.assertEqual(history["inbox"], [{"itemID": "i", "text": "original"}])

    def test_new_oversized_text_and_over_body_duplicate_are_limited(self):
        self.server.command_request("session.create", sessionID="s")
        status, _, result = self.server.command_request("session.prompt", sessionID="s", itemID="new", text="x" * 65537, resume=False)
        self.assertEqual(status, 413)
        self.assertEqual(result["error"]["code"], "LIMIT_EXCEEDED")
        history = self.server.command_request("session.history", sessionID="s")[2]["result"]
        self.assertEqual(history["inbox"], [])

        self.server.command_request("session.prompt", sessionID="s", itemID="duplicate", text="first", resume=False)
        prefix = b'{"id":0,"op":"session.prompt","sessionID":"s","itemID":"duplicate","text":null}'
        over_limit = prefix + b" " * (1024 * 1024 + 1 - len(prefix))
        self.assertEqual(len(over_limit), 1024 * 1024 + 1)
        status, _, result = self.server.request(raw=over_limit, headers={"Content-Type": "application/json", "Content-Length": str(len(over_limit))})
        self.assertEqual(status, 413)
        self.assertEqual(result["error"]["code"], "LIMIT_EXCEEDED")
        history = self.server.command_request("session.history", sessionID="s")[2]["result"]
        self.assertEqual(history["inbox"], [{"itemID": "duplicate", "text": "first"}])

    def test_concurrent_public_zero_ids_keep_their_command_results(self):
        for session in ("zero_a", "zero_b"):
            self.server.command_request("session.create", sessionID=session)
        outcomes = queue.Queue()

        def submit(session):
            outcomes.put((session, self.server.request(payload={"id": 0, "op": "session.prompt", "sessionID": session, "itemID": "item_" + session, "text": session, "resume": False})))

        threads = [threading.Thread(target=submit, args=(session,)) for session in ("zero_a", "zero_b")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
        received = [outcomes.get(timeout=1), outcomes.get(timeout=1)]
        self.assertEqual({session for session, _ in received}, {"zero_a", "zero_b"})
        for session, (status, _, response) in received:
            self.assertEqual(status, 200)
            self.assertEqual(response["id"], 0)
            self.assertEqual(response["result"], {"sessionID": session, "itemID": "item_" + session})

    def test_close_and_restart_keep_committed_history_without_replay(self):
        self.server.command_request("session.create", sessionID="s")
        self.server.command_request("session.prompt", sessionID="s", itemID="done", text="hello")
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            history = self.server.command_request("session.history", sessionID="s")[2]["result"]
            if history["lastExecution"] and history["lastExecution"]["status"] == "completed":
                break
            time.sleep(0.05)
        self.assertEqual(history["lastExecution"]["status"], "completed")
        committed_count = len(history["messages"])
        self.server.command_request("session.prompt", sessionID="s", itemID="pending", text="hello", resume=False)
        requests_before_restart = self.server.provider.requests.qsize()
        self.server.restart()
        self.assertEqual(self.server.provider.requests.qsize(), requests_before_restart)
        history = self.server.command_request("session.history", sessionID="s")[2]["result"]
        self.assertGreaterEqual(len(history["messages"]), committed_count)
        self.assertEqual(history["inbox"][0]["itemID"], "pending")
        while not self.server.provider.requests.empty():
            self.server.provider.requests.get_nowait()
        self.server.command_request("session.resume", sessionID="s")
        self.server.provider.requests.get(timeout=6)
        close_started = time.monotonic()
        status, _, reply = self.server.command_request("close")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        self.assertIsNone(reply["result"])
        self.assertEqual(self.server.process.wait(timeout=10), 0)
        self.assertLessEqual(time.monotonic() - close_started, 10)

    def test_idle_nonreading_subscribers_do_not_block_commands(self):
        subscribers = [self.server.subscribe() for _ in range(4)]
        for _, response, reader in subscribers:
            self.assertEqual(response.status, 200)
            self.assertEqual(reader.next(), ("connected", {"protocol": "m2b/2"}))
        self.server.command_request("session.create", sessionID="responsive")
        started = time.monotonic()
        status, _, result = self.server.command_request("session.history", sessionID="responsive")
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])
        self.assertLess(time.monotonic() - started, 2)
        for conn, _, _ in subscribers:
            conn.close()

    def test_signal_before_readiness_suppresses_ready(self):
        for sig in (signal.SIGINT, signal.SIGTERM):
            command = self.server.command.copy()
            command[command.index("--db") + 1] = str(self.server.root / f"signal-{sig}.sqlite")
            wrapper = self.server.root / f"delayed-bun-{sig}"
            wrapper.write_text("#!/usr/bin/env python3\nimport os\nimport time\ntime.sleep(0.5)\nbun = os.environ['OPENCODE_BUN']\nos.execv(bun, [bun, *os.sys.argv[1:]])\n")
            wrapper.chmod(0o755)
            command[command.index("--bun") + 1] = str(wrapper)
            process = subprocess.Popen(command, cwd=self.server.root, env=self.server.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            child_file = Path(f"/proc/{process.pid}/task/{process.pid}/children")
            deadline = time.monotonic() + 3
            startup_children = []
            while time.monotonic() < deadline:
                try:
                    startup_children = [int(value) for value in child_file.read_text().split()]
                except OSError:
                    pass
                if startup_children or process.poll() is not None:
                    break
                time.sleep(0.02)
            try:
                self.assertIsNone(process.poll(), "server exited before pre-ready signal")
                self.assertTrue(startup_children, "no owned startup child was observable before signal")
                process.send_signal(sig)
                process.wait(timeout=10)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=2)
            output = process.stdout.read()
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream and not stream.closed:
                    stream.close()
            self.assertEqual(output, b"")
            self.assertNotEqual(process.returncode, 0)
            for child in startup_children:
                child_deadline = time.monotonic() + 2
                while time.monotonic() < child_deadline:
                    try:
                        os.kill(child, 0)
                    except ProcessLookupError:
                        break
                    time.sleep(0.05)
                else:
                    self.fail("startup child remained alive after signal cleanup")

    def test_signal_during_active_sse_cleans_up_promptly(self):
        for sig in (signal.SIGINT, signal.SIGTERM):
            server = Server(self)
            try:
                server.provider.delay = 3
                server.command_request("session.create", sessionID="active")
                conn, _, reader = server.subscribe()
                self.assertEqual(reader.next(), ("connected", {"protocol": "m2b/2"}))
                server.command_request("session.prompt", sessionID="active", itemID="work", text="hello")
                period_name, period = reader.next()
                self.assertEqual(period_name, "execution.period.started")
                self.assertTrue(period["periodID"])
                root_name, root = reader.next()
                self.assertEqual(root_name, "execution.started")
                self.assertEqual((root["sessionID"], root["itemID"], root["periodID"]), ("active", "work", period["periodID"]))
                started = time.monotonic()
                server.process.send_signal(sig)
                self.assertNotEqual(server.process.wait(timeout=10), 0)
                self.assertLessEqual(time.monotonic() - started, 10)
                conn.close()
            finally:
                server.stop()

    def test_sse_disconnect_does_not_cancel_admitted_execution(self):
        self.server.command_request("session.create", sessionID="s")
        self.server.provider.delay = 0.2
        conn, _, reader = self.server.subscribe()
        reader.next()
        self.server.command_request("session.prompt", sessionID="s", itemID="i", text="hello")
        period_name, period = reader.next()
        self.assertEqual(period_name, "execution.period.started")
        root_name, root = reader.next()
        self.assertEqual(root_name, "execution.started")
        self.assertEqual((root["sessionID"], root["itemID"], root["periodID"]), ("s", "i", period["periodID"]))
        conn.close()
        deadline = time.monotonic() + 7
        while time.monotonic() < deadline:
            history = self.server.command_request("session.history", sessionID="s")[2]["result"]
            if history["lastExecution"] and history["lastExecution"]["status"] == "completed":
                break
            time.sleep(0.05)
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.server.command_request("session.awaitIdle", sessionID="s")

    def test_close_with_open_nonreading_sse_stays_within_bound(self):
        self.server.command_request("session.create", sessionID="s")
        conn, response, _ = self.server.subscribe()
        self.assertEqual(response.status, 200)
        self.server.provider.delay = 2
        self.server.command_request("session.prompt", sessionID="s", itemID="i", text="hello")
        started = time.monotonic()
        status, _, reply = self.server.command_request("close")
        self.assertEqual(status, 200)
        self.assertTrue(reply["ok"])
        self.assertEqual(self.server.process.wait(timeout=10), 0)
        self.assertLessEqual(time.monotonic() - started, 10)
        conn.close()

    def test_owned_child_exit_fails_server_and_reaps_child(self):
        child_file = Path(f"/proc/{self.server.process.pid}/task/{self.server.process.pid}/children")
        deadline = time.monotonic() + 5
        child = None
        while time.monotonic() < deadline:
            try:
                children = child_file.read_text().split()
            except OSError:
                children = []
            if children:
                child = int(children[0])
                break
            time.sleep(0.05)
        if child is None:
            self.skipTest("no owned child process is observable on this platform")
        os.kill(child, signal.SIGKILL)
        started = time.monotonic()
        deadline = started + 10
        while time.monotonic() < deadline and self.server.process.poll() is None:
            time.sleep(0.05)
        self.assertIsNotNone(self.server.process.poll())
        self.assertNotEqual(self.server.process.returncode, 0)
        self.assertLessEqual(time.monotonic() - started, 10)
        with self.assertRaises(ProcessLookupError):
            os.kill(child, 0)


if __name__ == "__main__":
    unittest.main()
