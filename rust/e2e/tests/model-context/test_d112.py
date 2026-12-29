import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import struct
import tempfile
import threading
import unittest
import zlib

from driver import Bridge, settings
from finalizer_markers import assert_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("d112.ts").resolve()


def png(rgb):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return base64.b64encode(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\0" + rgb)) + chunk(b"IEND", b"")
    ).decode("ascii")


class ModelContextD112(unittest.TestCase):
    def test_effect_experimental_generate_image_scope_failure(self):
        self.check_scope("failScope")

    def test_effect_experimental_generate_image_scope_interruption(self):
        self.check_scope("interruptScope")

    def check_scope(self, method):
        red, blue = png(bytes([255, 0, 0])), png(bytes([0, 0, 255]))
        journal = []
        usage = {"images": 2}
        data = [{"b64_json": value, "mime_type": "image/png"} for value in (red, blue)]
        images = [{"type": "image", "data": value, "mime": "image/png"} for value in (red, blue)]
        requests = [
            ("/v1/images/edits", {
                "model": "mapped", "prompt": "blend", "n": 2, "aspect_ratio": "16:9",
                "resolution": "2k", "response_format": "b64_json",
                "image": {"type": "image_url", "url": f"data:image/png;base64,{blue}"},
            }),
            ("/v1/images/generations", {"model": "m", "prompt": "sky", "response_format": "b64_json"}),
            ("GET", "/result"),
            ("/v1/images/generations", {"model": "m", "prompt": "sunset", "response_format": "b64_json"}),
        ]

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                journal.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                if self.path == "/v1/images/edits":
                    response = {"data": data, "usage": usage}
                elif journal[-1][1].get("prompt") == "sky":
                    response = {"data": [{"url": f"http://127.0.0.1:{server.server_port}/result"}]}
                else:
                    response = {"data": data[:1]}
                self.reply(json.dumps(response).encode(), "application/json")

            def do_GET(self):
                journal.append(("GET", self.path))
                self.reply(base64.b64decode(blue), "image/png")

            def reply(self, body, mime):
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory(prefix="d112-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d112-marker"
            scope = workspace / "d112-scope-marker"
            stage = workspace / "d112-stage"
            (workspace / "d112-input").write_text(f"http://127.0.0.1:{server.server_port}/v1\n{red}\n{blue}")
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                    instance = bridge.call(
                        "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                    )["instance"]
                    self.assertFalse(marker.exists())
                    self.assertFalse(scope.exists())
                    try:
                        result = bridge.call(
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d112",
                            method=method, input={}, timeoutMs=5000,
                        )
                    except AssertionError:
                        step = stage.read_text() if stage.exists() else "setup"
                        raise AssertionError(f"D112 {method} failed at {step}, request count {len(journal)}") from None
                    self.assertEqual(journal, requests)
                    self.assertEqual(result, [
                        {"images": images, "native": {"xai": {"usage": usage}}},
                        {"images": images[1:]},
                        {"images": images[:1]},
                    ])
                    assert_single_marker(self, scope)
                    self.assertFalse(marker.exists())
                    bridge.dispose(instance)
                    assert_single_marker(self, marker)
                    assert_single_marker(self, scope)
                    bridge.close()
                    assert_single_marker(self, marker)
                    assert_single_marker(self, scope)
                    self.assertEqual(journal, requests)
            finally:
                server.shutdown()
                thread.join()
