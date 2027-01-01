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
PLUGIN = Path(__file__).with_name("d116.ts").resolve()


def png(rgb):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return base64.b64encode(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\0" + rgb)) + chunk(b"IEND", b"")
    ).decode("ascii")


class ModelContextD116(unittest.TestCase):
    def test_effect_experimental_generate_decisions_scope_failure(self):
        self.check_scope("failScope")

    def test_effect_experimental_generate_decisions_scope_interruption(self):
        self.check_scope("interruptScope")

    def check_scope(self, method):
        image = png(bytes([255, 0, 0]))
        journal = []
        usage = {"input_tokens": 12, "output_tokens": 3, "cost": 0.25}
        questions = {
            "pick": {"type": "choice", "instructions": "Choose", "criteria": {"true": "yes", "other": None}},
            "rank": {"type": "score", "instructions": "Rank", "criteria": ["low", "high: urgent"]},
            "ok": {"type": "noul", "instructions": "Allow", "criteria": {"true": "allowed", "false": "denied"}},
            "skip": {"type": "noul", "instructions": "Skip"},
        }
        requests = []
        for model, text in [("mapped", "check"), ("m", "restored"), ("m", "repeat")]:
            state = [text, {"id": 7}, {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image}"}}]
            requests.append(("/v1/systemone", True, list(questions), {
                "model": model, "state": state, "questions": questions,
            }))

        def expected(probability):
            return {
                "answers": [
                    {"name": "pick", "type": "choice", "choice": True, "confidence": 0.9, "probabilities": [
                        {"value": True, "probability": 0.8}, {"value": "other", "probability": 0.2},
                    ]},
                    {"name": "rank", "type": "score", "score": 0.75, "confidence": 0.8, "probabilities": [
                        {"value": 0, "label": "low", "probability": 0.25},
                        {"value": 1, "label": "high", "probability": 0.75},
                    ]},
                    {"name": "ok", "type": "predicate", "probability": probability},
                    {"name": "skip", "type": "error", "reason": "refusal", "message": "declined"},
                ],
                "cost": 0.25,
                "tokens": {"input": 12, "output": 3},
                "native": {"openrouter": {"model": "served", "responseId": "r", "provider": "local", "usage": usage}},
            }

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                authorized = self.headers.get("Authorization") == "Bearer fixture"
                journal.append((self.path, authorized, list(request.get("questions", {})), request))
                response = {
                    "model": "served", "id": "r", "provider": "local", "usage": usage,
                    "answers": {
                        "skip": {"type": "refusal", "message": "declined"},
                        "ok": {"type": "noul", "noul": {"check": 0.7, "restored": 0.6, "repeat": 0.4}.get(request["state"][0])},
                        "rank": {"type": "score", "score": 0.75, "probabilities": {"1": 0.75, "0": 0.25}, "confidence": 0.8},
                        "pick": {"type": "choice", "choice": "true", "probabilities": {"other": 0.2, "true": 0.8}, "confidence": 0.9},
                    },
                }
                body = json.dumps(response).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory(prefix="d116-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d116-marker"
            scope = workspace / "d116-scope-marker"
            stage = workspace / "d116-stage"
            (workspace / "d116-input").write_text(f"http://127.0.0.1:{server.server_port}/v1\n{image}")
            (workspace / "d116-check.json").write_text(json.dumps(expected(0.7)))
            (workspace / "d116-restored.json").write_text(json.dumps(expected(0.6)))
            (workspace / "d116-repeat.json").write_text(json.dumps(expected(0.4)))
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
                            "rpc.call", instance=instance, rpcID="fixture.model-context.d116",
                            method=method, input={}, timeoutMs=5000,
                        )
                    except AssertionError:
                        step = stage.read_text() if stage.exists() else "setup"
                        raise AssertionError(f"D116 {method} failed at {step}, request count {len(journal)}") from None
                    self.assertEqual(journal, requests)
                    self.assertEqual(result, [expected(0.7), expected(0.6), expected(0.4)])
                    for record in result:
                        self.assertIs(record["answers"][0]["choice"], True)
                        self.assertIs(record["answers"][0]["probabilities"][0]["value"], True)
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
