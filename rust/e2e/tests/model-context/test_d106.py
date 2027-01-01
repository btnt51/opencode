from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d106.ts").resolve()


class ModelContextD106(unittest.TestCase):
    def test_promise_experimental_generate_text_errors(self):
        with tempfile.TemporaryDirectory(prefix="model-context-d106-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d106-marker"
            stage = workspace / "d106-stage"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                )["instance"]
                self.assertFalse(marker.exists())
                for method, expected in [
                    ("missing", "world"),
                    ("image", "c|after-image"),
                    ("video", "c|after-video"),
                    ("decision", "c|after-decision"),
                ]:
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d106",
                            method=method, input={}, timeoutMs=5000,
                        )
                    except AssertionError:
                        step = stage.read_text() if stage.exists() else "setup"
                        raise AssertionError(f"D106 {method} failed at {step}") from None
                    self.assertEqual(result, {"text": expected}, method)
                    self.assertFalse(marker.exists())
                bridge.dispose(instance)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)

    def test_promise_experimental_generate_text_http_errors(self):
        self.check_http_profile("default", {})

    def test_promise_experimental_generate_text_openai(self):
        self.check_http_profile("openai", {"store": False})

    def test_promise_experimental_generate_text_openai_store(self):
        self.check_http_profile("openai-store", {"store": True})

    def test_promise_experimental_generate_text_nvidia(self):
        self.check_http_profile("nvidia", {})

    def check_http_profile(self, profile, expected_options):
        plugin = Path(__file__).with_name("d106-http.ts").resolve()
        journal = []
        sessions = []
        requests = []

        def expect_post(prompt):
            requests.append(("/v1/chat/completions", True, True, {
                "model": "c", "messages": [{"role": "user", "content": prompt}],
                "stream": True, "stream_options": {"include_usage": True},
                **expected_options,
            }))

        def chunk(delta, finish):
            return "data: " + json.dumps({
                "id": "r", "object": "chat.completion.chunk", "created": 1, "model": "c",
                "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
            }) + "\n\n"

        stream = chunk({"role": "assistant", "content": "ok"}, None) + chunk({}, "stop") + "data: [DONE]\n\n"

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                authorized = self.headers.get("Authorization") == "Bearer fixture"
                session = self.headers.get("x-opencode-session", "")
                sessions.append(session)
                journal.append((self.path, authorized, session.startswith("ses_"), request))
                prompt = request["messages"][0]["content"]
                status = 200
                body = stream.encode()
                if prompt == "denied":
                    status = 401
                    body = b'{"error":{"message":"fixture denied"}}'
                elif prompt == "busy" or (
                    prompt == "retry" and sum(item[3]["messages"][0]["content"] == "retry" for item in journal) == 1
                ):
                    status = 503
                    body = b'{"error":{"message":"fixture busy"}}'
                self.send_response(status)
                if prompt == "busy":
                    self.send_header("x-should-retry", "false")
                self.send_header("Content-Type", "text/event-stream" if status == 200 else "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory(prefix="d106-http-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d106-http-marker"
            stage = workspace / "d106-http-stage"
            (workspace / "d106-http-url").write_text(f"http://127.0.0.1:{server.server_port}/v1")
            (workspace / "d106-http-profile").write_text(profile)
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                    instance = bridge.call(
                        "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(plugin)],
                    )["instance"]
                    self.assertFalse(marker.exists())

                    def call(method, expected):
                        limits = {"timeoutMs": 15000, "timeout": 20} if method == "retry" else {"timeoutMs": 5000}
                        try:
                            result = bridge.call(
                                "rpc.call", instance=instance, rpcID="fixture.model-context.d106-http",
                                method=method, input={}, **limits,
                            )
                        except AssertionError:
                            step = stage.read_text() if stage.exists() else "setup"
                            raise AssertionError(f"D106 {method} failed at {step}, POST count {len(journal)}") from None
                        self.assertEqual(result, expected, method)
                        self.assertEqual(journal, requests, method)
                        for _, _, _, body in journal:
                            if "store" in expected_options:
                                self.assertIs(body["store"], expected_options["store"])
                        self.assertFalse(marker.exists())

                    for case in ("variant", "denied", "busy"):
                        if case != "variant":
                            expect_post(case)
                        call(case, {"rejected": case})
                        expect_post("recover")
                        call("recover", {"text": "ok"})
                    expect_post("retry")
                    expect_post("retry")
                    call("retry", {"text": "ok"})
                    self.assertTrue(sessions[-1] == sessions[-2], "retry changed session")
                    bridge.dispose(instance)
                    assert_single_marker(self, marker)
                    bridge.close()
                    assert_single_marker(self, marker)
                    self.assertEqual(journal, requests)
            finally:
                server.shutdown()
                thread.join()
