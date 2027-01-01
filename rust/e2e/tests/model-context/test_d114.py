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
PLUGIN = Path(__file__).with_name("d114.ts").resolve()


def png(rgb):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return base64.b64encode(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\0" + rgb)) + chunk(b"IEND", b"")
    ).decode("ascii")


class ModelContextD114(unittest.TestCase):
    def test_promise_experimental_generate_decisions_errors(self):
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

        def expect_post(model, text):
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

        invalid_keys = {"badKey": "bad", "emptyKey": "", "fractionalKey": "0.5"}
        invalid_answers = ["foreignChoice", "incomplete", "wrongType", "outOfRange", *invalid_keys]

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
                        "ok": {"type": "noul", "noul": 0.7},
                        "rank": {"type": "score", "score": 0.75, "probabilities": {"1": 0.75, "0": 0.25}, "confidence": 0.8},
                        "pick": {"type": "choice", "choice": "true", "probabilities": {"other": 0.2, "true": 0.8}, "confidence": 0.9},
                    },
                }
                text = request["state"][0]
                status = 200
                if text == "denied":
                    status = 401
                    response = {"error": {"message": "fixture denied"}}
                elif text == "noRetry" or (
                    text == "retry" and sum(item[3]["state"][0] == "retry" for item in journal) == 1
                ):
                    status = 503
                    response = {"error": {"message": "fixture busy"}}
                elif text == "mismatch":
                    response = {"model": "served", "answers": {}}
                elif text == "foreignChoice":
                    response["answers"]["pick"]["choice"] = "unknown"
                elif text == "incomplete":
                    del response["answers"]["pick"]["probabilities"]["other"]
                elif text == "wrongType":
                    response["answers"]["pick"] = {"type": "noul", "noul": 0.7}
                elif text == "outOfRange":
                    response["answers"]["rank"]["score"] = 2
                elif text in invalid_keys:
                    response["answers"]["rank"]["probabilities"] = {"1": 0.75, invalid_keys[text]: 0.25}
                body = json.dumps(response).encode()
                self.send_response(status)
                if text == "noRetry":
                    self.send_header("x-should-retry", "false")
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with HTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory(prefix="d114-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "d114-marker"
            stage = workspace / "d114-stage"
            (workspace / "d114-input").write_text(f"http://127.0.0.1:{server.server_port}/v1\n{image}")
            (workspace / "d114-expected.json").write_text(json.dumps(expected(0.7)))
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                    instance = bridge.call(
                        "instance.open", timeout=70, directory=str(workspace), mode="promise", plugins=[str(PLUGIN)],
                    )["instance"]
                    self.assertFalse(marker.exists())

                    def call(method, response):
                        limits = {"timeoutMs": 15000, "timeout": 20} if method == "retry" else {"timeoutMs": 5000}
                        try:
                            result = bridge.call(
                                "rpc.call", instance=instance, rpcID="fixture.model-context.d114",
                                method=method, input={}, **limits,
                            )
                        except AssertionError:
                            step = stage.read_text() if stage.exists() else "setup"
                            raise AssertionError(f"D114 {method} failed at {step}, POST count {len(journal)}") from None
                        self.assertEqual(journal, requests, method)
                        self.assertEqual(result, response, method)
                        self.assertFalse(marker.exists())
                        if method in ("recover", "retry"):
                            self.assertIs(result["answers"][0]["choice"], True)
                            self.assertIs(result["answers"][0]["probabilities"][0]["value"], True)

                    for case in [
                        "questions", "choices", "levels", "duplicate", "missing", "chat", "image",
                        "video", "variant", "denied", "noRetry", "mismatch", *invalid_answers,
                    ]:
                        if case in ("denied", "noRetry", "mismatch", *invalid_answers):
                            expect_post("m", case)
                        call(case, {"rejected": case})
                        expect_post("mapped" if case == "questions" else "m", "recover")
                        call("recover", expected(0.7))
                    expect_post("m", "retry")
                    expect_post("m", "retry")
                    call("retry", expected(0.7))
                    bridge.dispose(instance)
                    assert_single_marker(self, marker)
                    bridge.close()
                    assert_single_marker(self, marker)
                    self.assertEqual(journal, requests)
            finally:
                server.shutdown()
                thread.join()
