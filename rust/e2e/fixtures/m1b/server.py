"""Deterministic loopback OpenAI-compatible SSE fixture for M1B CLI tests."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


SECRET_SENTINEL = "M1B_PROVIDER_SECRET_SENTINEL"


class FixtureServer:
    def __init__(self):
        self.requests = []
        self.disconnects = 0
        self.expected_authorization = None
        self.boundary_candidate_bytes = None
        self.boundary_ready = threading.Event()
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)
                try:
                    payload = json.loads(body)
                except Exception:
                    payload = {}
                headers = {key.lower(): value for key, value in self.headers.items()}
                with owner.lock:
                    owner.requests.append({"path": self.path, "payload": payload, "headers": headers})
                    expected_authorization = owner.expected_authorization

                if expected_authorization is not None and headers.get("authorization") != expected_authorization:
                    data = json.dumps({"error": {"message": "fixture authentication required"}}).encode()
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                scenario = payload.get("model", "fixture")
                if scenario == "http500":
                    data = json.dumps({"error": {"message": SECRET_SENTINEL}}).encode()
                    self.send_response(500)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()

                def emit(value):
                    wire = ("data: " + json.dumps(value, separators=(",", ":")) + "\n\n").encode()
                    self.wfile.write(wire)
                    self.wfile.flush()

                def emit_done():
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()

                def chunk(delta=None, finish=None, usage=None, tool_calls=None):
                    result = {"id": "fixture", "object": "chat.completion.chunk", "created": 1, "model": scenario,
                              "choices": [{"index": 0, "delta": delta or {}, "finish_reason": finish}]}
                    if usage is not None:
                        result["usage"] = usage
                    if tool_calls is not None:
                        result["choices"][0]["delta"]["tool_calls"] = tool_calls
                    return result

                try:
                    if scenario == "tool":
                        emit(chunk(tool_calls=[{"index": 0, "id": "call-1", "type": "function", "function": {"name": "mark", "arguments": "{\"marker\":"}}]))
                        emit(chunk(tool_calls=[{"index": 0, "function": {"arguments": "\"ok\"}"}}]))
                    elif scenario == "stall":
                        emit(chunk(delta={"content": "waiting"}))
                        time.sleep(8)
                    elif scenario == "missing-finish":
                        emit(chunk(delta={"content": "unfinished"}))
                    elif scenario == "large":
                        for _ in range(10):
                            emit(chunk(delta={"content": "x" * (900 * 1024)}))
                    elif scenario == "burst":
                        for _ in range(150):
                            emit(chunk(delta={"content": "b" * (12 * 1024)}))
                    elif scenario == "boundary":
                        for _ in range(8):
                            emit(chunk(delta={"content": "p" * (930 * 1024)}))
                        if not owner.boundary_ready.wait(timeout=20):
                            return
                        with owner.lock:
                            candidate_bytes = owner.boundary_candidate_bytes
                        if candidate_bytes is None:
                            return
                        emit(chunk(delta={"content": "c" * candidate_bytes}))
                    elif scenario == "cancel":
                        emit(chunk(delta={"content": "before"}))
                        for _ in range(20):
                            time.sleep(0.2)
                            emit(chunk(delta={"content": "after"}))
                    else:
                        emit(chunk(delta={"content": "hello "}))
                        emit(chunk(delta={"content": "world"}))
                    if scenario != "missing-finish":
                        emit(chunk(finish="tool_calls" if scenario == "tool" else "stop"))
                        usage = {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5} if scenario in ("fixture", "tool") else {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
                        emit({"id": "fixture", "object": "chat.completion.chunk", "created": 1, "model": scenario, "choices": [], "usage": usage})
                    emit_done()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    with owner.lock:
                        owner.disconnects += 1

            def do_GET(self):
                data = b"{}"
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def start(self):
        self.thread.start()

    def close(self):
        self.boundary_ready.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

