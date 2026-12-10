"""Differential public SSE framing coverage for the native Rust agent CLI."""

import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from test_m2a_agent import Agent


def _response_bodies():
    tool = {
        "choices": [{
            "index": 0,
            "delta": {"tool_calls": [{
                "index": 0,
                "id": "call-framing",
                "type": "function",
                "function": {"name": "echo", "arguments": '{"text":"before café"}'},
            }]},
            "finish_reason": None,
        }]
    }
    tool_done = {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}
    final = {"choices": [{"index": 0, "delta": {"content": "final café"}, "finish_reason": None}]}
    finished = {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
    first = (
        b": keepalive\r\n\r\n"
        + ("data: " + json.dumps(tool, ensure_ascii=False) + "\r\n\r\n").encode("utf-8")
        + ("data: " + json.dumps(tool_done) + "\r\n\r\n").encode()
        + b'data: {"choices":[],"usage":{"total_tokens":1}}\r\n\r\n'
        + b"data: [DONE]\r\n\r\n"
    )
    second = (
        b": keepalive\r\n\r\n"
        + ("data: " + json.dumps(final, ensure_ascii=False) + "\r\n\r\n").encode("utf-8")
        + ("data: " + json.dumps(finished) + "\r\n\r\n").encode()
        + b'data: {"choices":[],"usage":{"total_tokens":2}}\r\n\r\n'
        + b"data: [DONE]\r\n\r\n"
    )
    return [first, second]


class LoopbackProvider:
    def __init__(self, fragmented, bodies=None):
        self.fragmented = fragmented
        self.requests = []
        self.bodies = list(bodies or _response_bodies())
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                owner.requests.append(json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0")))))
                body = owner.bodies.pop(0)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Connection", "close")
                if owner.fragmented:
                    self.send_header("Transfer-Encoding", "chunked")
                else:
                    self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                pieces = [body[index:index + 1] for index in range(len(body))] if owner.fragmented else [body]
                for piece in pieces:
                    if owner.fragmented:
                        self.wfile.write(f"{len(piece):X}\r\n".encode() + piece + b"\r\n")
                    else:
                        self.wfile.write(piece)
                    self.wfile.flush()
                if owner.fragmented:
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
                self.close_connection = True

            def log_message(self, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class NativeAgentSSEFramingTests(unittest.TestCase):
    def _run(self, fragmented, bodies=None):
        with tempfile.TemporaryDirectory(prefix="refactor-sse-") as root:
            provider = LoopbackProvider(fragmented, bodies)
            agent = Agent(root, provider)
            try:
                agent.ready()
                self.assertTrue(agent.request({"id": 1, "op": "session.create", "sessionID": "s1"})["ok"])
                agent.request({"id": 2, "op": "session.prompt", "sessionID": "s1", "itemID": "i1", "text": "go"})
                events = []
                while True:
                    event = agent.read()
                    events.append(event)
                    if event.get("event") in ("execution.completed", "execution.failed", "execution.interrupted"):
                        break
                history = agent.request({"id": 3, "op": "session.history", "sessionID": "s1"})["result"]
                public_text = [(message["role"], message.get("content")) for message in history["messages"]]
                tool_messages = provider.requests[1]["messages"] if len(provider.requests) > 1 else []
                return {
                    "event_names": [event.get("event") for event in events],
                    "terminal": events[-1],
                    "history_text": public_text,
                    "tool_exchange": [(message.get("role"), message.get("tool_call_id"), message.get("content")) for message in tool_messages if message.get("role") == "tool"],
                    "provider_requests": len(provider.requests),
                }
            finally:
                if agent.proc.poll() is None:
                    try:
                        agent.send({"id": "cleanup", "op": "close"})
                        agent.read(8)
                    except (BrokenPipeError, AssertionError, OSError):
                        agent.proc.kill()
                    agent.proc.wait(timeout=10)
                agent.close_streams()
                provider.close()

    def test_fragmented_chunked_sse_matches_whole_body(self):
        whole = self._run(False)
        fragmented = self._run(True)
        self.assertEqual(fragmented["event_names"], whole["event_names"])
        self.assertEqual(fragmented["terminal"].get("event"), "execution.completed")
        self.assertEqual(fragmented["history_text"], whole["history_text"])
        self.assertEqual(fragmented["history_text"][-1], ("assistant", "final café"))
        self.assertEqual(fragmented["tool_exchange"], whole["tool_exchange"])
        self.assertEqual(fragmented["tool_exchange"], [("tool", "call-framing", "JS:before café")])
        self.assertEqual(fragmented["provider_requests"], whole["provider_requests"])
        self.assertEqual(fragmented["provider_requests"], 2)

    def test_sse_event_limit_accepts_exact_size_and_rejects_one_over(self):
        exact = self._run(False, [_comment_event(65536) + _short_text_response()])
        self.assertEqual(exact["terminal"].get("event"), "execution.completed")
        self.assertEqual(exact["history_text"][-1], ("assistant", "limit-ok"))
        self.assertEqual(exact["provider_requests"], 1)

        over = self._run(False, [_comment_event(65537) + _short_text_response()])
        self.assertEqual(over["terminal"].get("event"), "execution.failed")
        self.assertEqual(over["terminal"].get("code"), "LIMIT_EXCEEDED")
        self.assertEqual(over["provider_requests"], 1)

    def test_sse_response_limit_accepts_exact_size_and_rejects_one_over(self):
        exact_body = _response_of_size(1048576)
        self.assertEqual(len(exact_body), 1048576)
        exact = self._run(False, [exact_body])
        self.assertEqual(exact["terminal"].get("event"), "execution.completed")
        self.assertEqual(exact["history_text"][-1], ("assistant", "limit-ok"))
        self.assertEqual(exact["provider_requests"], 1)

        over_body = _response_of_size(1048577)
        self.assertEqual(len(over_body), 1048577)
        over = self._run(False, [over_body])
        self.assertEqual(over["terminal"].get("event"), "execution.failed")
        self.assertEqual(over["terminal"].get("code"), "LIMIT_EXCEEDED")
        self.assertEqual(over["provider_requests"], 1)


def _comment_event(size):
    if size < 6:
        raise ValueError("SSE comment event must include its framing")
    return b": " + b"x" * (size - 6) + b"\r\n\r\n"


def _comment_prefix(size):
    result = bytearray()
    remaining = size
    while remaining:
        part = min(65536, remaining)
        if 0 < remaining - part < 6:
            part -= 6 - (remaining - part)
        result.extend(_comment_event(part))
        remaining -= part
    return bytes(result)


def _short_text_response():
    return (
        b'data: {"choices":[{"index":0,"delta":{"content":"limit-ok"},"finish_reason":null}]}\r\n\r\n'
        b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\r\n\r\n'
        b"data: [DONE]\r\n\r\n"
    )


def _response_of_size(size):
    body = _short_text_response()
    return _comment_prefix(size - len(body)) + body
