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
PLUGIN = Path(__file__).with_name("d109.ts").resolve()


def png(rgb):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return base64.b64encode(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\0" + rgb)) + chunk(b"IEND", b"")
    ).decode("ascii")


class ModelContextD109(unittest.TestCase):
    def test_promise_experimental_generate_image_order(self):
        red, blue = png(bytes([255, 0, 0])), png(bytes([0, 0, 255]))
        journal = []
        usage = {"images": 2}
        data = [{"b64_json": value, "mime_type": "image/png"} for value in (red, blue)]
        images = [{"type": "image", "data": value, "mime": "image/png"} for value in (red, blue)]
        requests = [
            ("/v1/images/edits", {
                "model": "mapped", "prompt": "blend", "n": 2, "aspect_ratio": "16:9",
                "resolution": "2k", "response_format": "b64_json", "seed": 42,
                "images": [{"type": "image_url", "url": f"data:image/png;base64,{value}"} for value in (blue, red)],
            }),
            ("/v1/images/generations", {"model": "m", "prompt": "sky", "response_format": "b64_json", "seed": 42}),
            ("/v1/images/generations", {
                "model": "m", "prompt": "sunset", "response_format": "b64_json", "seed": 42,
                "aspect_ratio": "0:1", "resolution": "1k",
            }),
        ]

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                payload = json.dumps(request).lower()
                forbidden = ("apikey", "accesstoken", "authtoken", "authorization", "fixture", "fixture-access", "fixture-auth")
                if self.headers.get_all("Authorization") != ["Bearer fixture"]:
                    journal.append((self.path, "invalid authorization"))
                elif any(value in payload for value in forbidden):
                    journal.append((self.path, "credentials in JSON"))
                else:
                    journal.append((self.path, request))
                if self.path == "/v1/images/edits":
                    response = {"data": data, "usage": usage}
                else:
                    response = {"data": data[:1] if request.get("prompt") == "sunset" else data[1:]}
                body = json.dumps(response).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory(prefix="d109-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d109-marker"
            stage = workspace / "d109-stage"
            (workspace / "d109-input").write_text(f"http://127.0.0.1:{server.server_port}/v1\n{red}\n{blue}")
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                    instance = bridge.call(
                        "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                    )["instance"]
                    self.assertFalse(marker.exists())
                    for index, (method, expected) in enumerate([
                        ("edit", {"images": images, "native": {"xai": {"usage": usage}}}),
                        ("generate", {"images": images[1:]}),
                        ("dimensions", {"images": images[:1]}),
                    ], start=1):
                        try:
                            result = bridge.call(
                                "rpc.call", instance=instance, rpcID="fixture.model-context.d109",
                                method=method, input={}, timeoutMs=5000,
                            )
                        except AssertionError:
                            step = stage.read_text() if stage.exists() else "setup"
                            raise AssertionError(f"D109 {method} failed at {step}, POST count {len(journal)}") from None
                        self.assertEqual(journal, requests[:index])
                        self.assertEqual(result, expected, method)
                        self.assertFalse(marker.exists())
                    bridge.dispose(instance)
                    assert_single_marker(self, marker)
                    bridge.close()
                    assert_single_marker(self, marker)
                    self.assertEqual(journal, requests)
            finally:
                server.shutdown()
                thread.join()
