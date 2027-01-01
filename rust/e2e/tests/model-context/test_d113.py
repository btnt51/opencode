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
PLUGIN = Path(__file__).with_name("d113.ts").resolve()


def png(rgb):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return base64.b64encode(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\0" + rgb)) + chunk(b"IEND", b"")
    ).decode("ascii")


class ModelContextD113(unittest.TestCase):
    def test_promise_experimental_generate_decisions_order(self):
        image = png(bytes([255, 0, 0]))
        second = png(bytes([0, 0, 255]))
        journal = []
        usage = {"input_tokens": 12, "output_tokens": 3, "cost": 0.25}
        questions = {
            "pick": {"type": "choice", "instructions": "Choose", "criteria": {"true": "yes", "other": None}},
            "rank": {"type": "score", "instructions": "Rank", "criteria": ["low", "high: urgent"]},
            "ok": {"type": "noul", "instructions": "Allow", "criteria": {"true": "allowed", "false": "denied"}},
            "skip": {"type": "noul", "instructions": "Skip"},
        }
        first_asset = {"type": "image", "format": "png", "data_base64": image}
        next_asset = {"type": "image", "format": "png", "data_base64": second}
        inline = {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image}"}}
        requests = [
            {"model": "mapped", "state": ["check", {"id": 7}, inline]},
            {"model": "m", "state": ["repeat", {"id": 7}, inline]},
            {"model": "assets", "state": ["check", "<image-1>"], "assets": {"<image-1>": first_asset}},
            {"model": "assets", "state": ["check", "<image-1>", "<image-2>"],
             "assets": {"<image-1>": first_asset, "<image-2>": next_asset}},
            {"model": "assets", "state": ["keep <image-1>", {"nested": ["<image-2>"]}, "<image-4>", "<image-5>"],
             "assets": {"<image-4>": first_asset, "<image-5>": next_asset},
             "questions": {**questions, "skip": {"type": "noul", "instructions": "check <image-3>"}}},
            {"model": "state", "state": [
                "check",
                {"type": "file", "file": {"filename": "a.bin", "file_data": f"data:application/x-fixture;base64,{image}"}},
                {"type": "input_audio", "input_audio": {"data": "YWJj", "format": "constructor"}},
                {"type": "input_audio", "input_audio": {"data": "YWJj", "format": "wav"}},
            ]},
        ]
        methods = ["mapped", "restored", "single", "pair", "collision", "state"]

        def expected(method):
            probability = 0.7 if method == "mapped" else 0.4
            result = {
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

            if method == "state":
                result["answers"][0]["probabilities"] = [
                    {"value": True, "probability": 0.2}, {"value": "other", "probability": 0.3},
                ]
                result["native"]["openrouter"] = {
                    "model": "override", "usage": {"custom": 7}, "extra": True, "responseId": "r", "provider": "local",
                }
            return result

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                index = len(journal)
                target = requests[index] if index < len(requests) else {}
                payload = json.dumps(request).lower()
                forbidden = ("apikey", "accesstoken", "authtoken", "authorization", '"fixture"', "fixture-access", "fixture-auth")
                checks = {
                    "path": self.path == "/v1/systemone",
                    "authorization": self.headers.get_all("Authorization") == ["Bearer fixture"],
                    "credentials absent": all(token not in payload for token in forbidden),
                    "question order": list(request.get("questions", {})) == list(questions),
                    "body": request == {"seed": 42, "questions": questions, **target},
                }
                journal.append([key for key, passed in checks.items() if not passed])
                response = {
                    "model": "served", "id": "r", "provider": "local", "usage": usage,
                    "answers": {
                        "skip": {"type": "refusal", "message": "declined"},
                        "ok": {"type": "noul", "noul": 0.7 if len(journal) == 1 else 0.4},
                        "rank": {"type": "score", "score": 0.75, "probabilities": {"1": 0.75, "0": 0.25}, "confidence": 0.8},
                        "pick": {"type": "choice", "choice": "true", "probabilities": {"other": 0.2, "true": 0.8}, "confidence": 0.9},
                    },
                }
                if target.get("model") == "state":
                    response["answers"]["pick"]["probabilities"] = {"other": 0.3, "true": 0.2}
                    response["provider_metadata"] = {
                        "openrouter": {"model": "override", "usage": {"custom": 7}, "extra": True},
                    }
                body = json.dumps(response).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory(prefix="d113-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d113-marker"
            stage = workspace / "d113-stage"
            (workspace / "d113-input").write_text(f"http://127.0.0.1:{server.server_port}/v1\n{image}\n{second}")
            for method in methods:
                key = {"mapped": "check", "restored": "repeat"}.get(method, method)
                (workspace / f"d113-{key}.json").write_text(json.dumps(expected(method)))
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                    instance = bridge.call(
                        "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                    )["instance"]
                    self.assertFalse(marker.exists())
                    for index, method in enumerate(methods, start=1):
                        try:
                            result = bridge.call(
                                "rpc.call", instance=instance, rpcID="fixture.model-context.d113",
                                method=method, input={}, timeoutMs=5000,
                            )
                        except AssertionError:
                            step = stage.read_text() if stage.exists() else "setup"
                            raise AssertionError(f"D113 {method} failed at {step}, POST count {len(journal)}") from None
                        self.assertEqual(journal, [[] for _ in range(index)], method)
                        self.assertEqual(result, expected(method), method)
                        self.assertIs(result["answers"][0]["choice"], True)
                        self.assertIs(result["answers"][0]["probabilities"][0]["value"], True)
                        self.assertFalse(marker.exists())
                    bridge.dispose(instance)
                    assert_single_marker(self, marker)
                    bridge.close()
                    assert_single_marker(self, marker)
                    self.assertEqual(journal, [[] for _ in requests])
            finally:
                server.shutdown()
                thread.join()
