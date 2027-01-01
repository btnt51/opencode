import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import struct
import tempfile
import threading
import time
import unittest
import zlib

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d110.ts").resolve()


def png(rgb):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return base64.b64encode(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\0" + rgb)) + chunk(b"IEND", b"")
    ).decode("ascii")


class ModelContextD110(unittest.TestCase):
    def test_promise_experimental_generate_image_errors(self):
        blue = png(bytes([0, 0, 255]))
        journal = []
        arrivals = []
        requests = []
        expected = {"images": [{"type": "image", "data": blue, "mime": "image/png"}]}
        methods = [
            "zero", "fraction", "invalidData", "aspect", "variant",
            "missing", "chat", "video", "decision", "denied",
            "retry", "noRetry", "recover",
            "persistent", "recover", "seconds", "recover", "milliseconds", "recover",
        ]

        def generation(model, prompt):
            return ("/v1/images/generations", {"model": model, "prompt": prompt, "response_format": "b64_json"})

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                arrivals.append(time.monotonic_ns())
                journal.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                prompt = journal[-1][1].get("prompt")
                status = 200
                response = {"data": [{"b64_json": blue, "mime_type": "image/png"}]}
                if prompt == "denied":
                    status = 401
                    response = {"error": {"message": "fixture denied"}}
                if prompt == "persistent":
                    status = 503
                    attempt = sum(body.get("prompt") == "persistent" for _, body in journal)
                    response = {"error": {"message": f"fixture busy {attempt}"}}
                if prompt in ("noRetry", "seconds", "milliseconds") or (
                    prompt == "retry" and sum(body.get("prompt") == "retry" for _, body in journal) == 1
                ):
                    status = 503
                    response = {"error": {"message": "fixture busy"}}
                body = json.dumps(response).encode()
                self.send_response(status)
                if prompt == "retry" and status == 503:
                    self.send_header("Retry-After", "3")
                if prompt in ("noRetry", "seconds", "milliseconds"):
                    self.send_header("x-should-retry", "false")
                if prompt in ("seconds", "milliseconds"):
                    self.send_header("Retry-After", "2")
                if prompt == "milliseconds":
                    self.send_header("retry-after-ms", "12.25")
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory(prefix="d110-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d110-marker"
            stage = workspace / "d110-stage"
            (workspace / "d110-input").write_text(f"http://127.0.0.1:{server.server_port}/v1\n{blue}")
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                    instance = bridge.call(
                        "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                    )["instance"]
                    self.assertFalse(marker.exists())
                    for method in methods:
                        rejected = method in ("noRetry", "persistent", "seconds", "milliseconds")
                        if method == "denied":
                            requests.append(generation("m", "denied"))
                        if method == "retry":
                            requests.extend([generation("m", "retry")] * 2)
                        elif rejected:
                            requests.extend([generation("m", method)] * (4 if method == "persistent" else 1))
                        elif method == "recover":
                            requests.append(generation("m", "after-noRetry"))
                        else:
                            requests.append(generation("mapped" if method == "zero" else "m", f"after-{method}"))
                        limits = {
                            "retry": {"timeoutMs": 15000, "timeout": 20},
                            "persistent": {"timeoutMs": 40000, "timeout": 45},
                        }.get(method, {"timeoutMs": 5000})
                        try:
                            result = bridge.call(
                                "rpc.call", instance=instance, rpcID="fixture.model-context.d110",
                                method=method, input={}, **limits,
                            )
                        except AssertionError:
                            step = stage.read_text() if stage.exists() else "setup"
                            raise AssertionError(f"D110 {method} failed at {step}, POST count {len(journal)}") from None
                        self.assertEqual(journal, requests)
                        if method == "retry":
                            self.assertGreaterEqual(arrivals[-1] - arrivals[-2], 3_000_000_000)
                        self.assertEqual(result, {"rejected": True} if rejected else expected, method)
                        self.assertFalse(marker.exists())
                    bridge.dispose(instance)
                    assert_single_marker(self, marker)
                    bridge.close()
                    assert_single_marker(self, marker)
                    self.assertEqual(journal, requests)
            finally:
                server.shutdown()
                thread.join()
