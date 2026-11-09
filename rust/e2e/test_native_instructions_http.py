import json
import hashlib
import os
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


TOKEN = "native_instructions_http_test_token_0123456789"


def canonical_value_bytes(value):
    serialized = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    serialized = "".join(f"\\u{ord(char):04x}" if 0xD800 <= ord(char) <= 0xDFFF else char for char in serialized)
    return serialized.encode("utf-8")


class ProviderHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        request_body = self.rfile.read(size)
        self.server.requests.append(request_body)
        payload = b'data: {"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}\n\ndata: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'
        self.server.responses.append(payload)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.wfile.flush()

    def log_message(self, *_args):
        pass


class NativeServer:
    def __init__(self, instructions="v2"):
        self.root = tempfile.TemporaryDirectory(prefix="ni-http-")
        self.path = Path(self.root.name)
        self.proc = None
        self.provider = None
        self.provider_thread = None
        self.ready = None
        self.lines = []
        self.reader_error = None
        self.reader = None
        self.trace = {"instructions_mode": instructions, "http": [], "sse": [], "provider": [], "cleanup": {}}
        self.artifact = Path(os.environ["OPENCODE_NI_ARTIFACTS"]) / (self.path.name + ".json")
        try:
            self._initialize(instructions)
        except BaseException as original:
            try:
                self.close()
            except Exception as cleanup_error:
                original.add_note(f"owned harness cleanup also failed: {type(cleanup_error).__name__}: {cleanup_error}")
            raise

    def _initialize(self, instructions):
        self.home = self.path / "home"
        self.xdg = self.path / "xdg"
        self.project = self.path / "project"
        self.config = self.path / "config"
        for directory in (self.home, self.xdg, self.project, self.config):
            directory.mkdir()
        self.database = self.path / "state.sqlite"
        self.provider = ThreadingHTTPServer(("127.0.0.1", 0), ProviderHandler)
        self.provider.requests = []
        self.provider.responses = []
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self._start(instructions)

    def _start(self, instructions):
        binary = os.environ["OPENCODE_RUST_BIN"]
        bun = os.environ["OPENCODE_BUN"]
        host = os.environ["OPENCODE_BRIDGE_HOST"]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.xdg),
            "OPENCODE_TEST_HOME": str(self.home),
            "OPENCODE_RUST_HTTP_TOKEN": TOKEN,
            "RUST_BACKTRACE": "0",
        }
        args = [binary, "serve", "--db", str(self.database), "--directory", str(self.project),
                "--base-url", f"http://127.0.0.1:{self.provider.server_port}/v1",
                "--model", "fixture-model", "--bun", bun, "--host", host,
                "--timeout-ms", "60000", "--tool-policy", "none", "--max-steps", "4",
                "--step-accounting", "logical", "--instructions", instructions,
                "--restart-recovery", "managed", "--port", "0"]
        if instructions == "v2":
            args.extend(["--instruction-config", str(self.config)])
        self.proc = subprocess.Popen(args, cwd=self.project, env=env, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                     bufsize=1)
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.reader.start()
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline and self.proc.poll() is None:
            if self.ready:
                return
            time.sleep(0.02)
        raise AssertionError("server failed to emit readiness")

    def _read_stdout(self):
        try:
            for line in self.proc.stdout:
                self.lines.append(line.rstrip("\n"))
                if self.ready is None:
                    record = json.loads(line)
                    if record.get("event") == "ready" and record.get("protocol") == "m2b/2":
                        self.ready = record
                        self.base = record["url"]
        except Exception as error:
            self.reader_error = error

    def request(self, method, path, body=None, content_type="application/json"):
        headers = {"Authorization": f"Bearer {TOKEN}"}
        data = body
        if body is not None:
            headers["Content-Type"] = content_type
        req = Request(self.base + path, data=data, headers=headers, method=method)
        try:
            response = urlopen(req, timeout=5)
        except HTTPError as error:
            response = error
        except Exception as error:
            self.trace["http"].append({
                "method": method,
                "path": path,
                "request_headers": list(headers.items()),
                "request_body_hex": body.hex() if body is not None else None,
                "transport_error": f"{type(error).__name__}: {error}",
            })
            raise
        raw = response.read()
        response_headers = list(response.headers.raw_items())
        self.trace["http"].append({
            "method": method,
            "path": path,
            "request_headers": list(headers.items()),
            "request_body_hex": body.hex() if body is not None else None,
            "status": response.status,
            "response_headers": response_headers,
            "response_body_hex": raw.hex(),
        })
        return response.status, dict(response.headers.items()), raw

    def command(self, command, raw=None):
        body = raw if raw is not None else json.dumps(command, ensure_ascii=True, separators=(",", ":")).encode()
        status, headers, response = self.request("POST", "/experimental/m2/command", body)
        return status, headers, response, json.loads(response) if response else None

    def sse(self):
        req = Request(self.base + "/experimental/m2/events", headers={"Authorization": f"Bearer {TOKEN}"})
        response = urlopen(req, timeout=5)
        self.sse_response = response
        self.sse_buffer = bytearray()
        self.trace["sse_request"] = {
            "method": "GET",
            "path": "/experimental/m2/events",
            "headers": list(req.header_items()),
        }
        self.trace["sse_headers"] = {
            "status": response.status,
            "headers": list(response.headers.raw_items()),
        }
        return self.next_event()

    def next_event(self, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            chunk = self.sse_response.read(1)
            if not chunk:
                raise AssertionError("SSE stream ended before expected event")
            self.sse_buffer.extend(chunk)
            if self.sse_buffer.endswith(b"\n\n") or self.sse_buffer.endswith(b"\r\n\r\n"):
                raw = bytes(self.sse_buffer)
                self.sse_buffer.clear()
                fields = {}
                for line in raw.decode("utf-8").replace("\r\n", "\n").splitlines():
                    if line.startswith("event:"):
                        fields["event"] = line[6:].strip()
                    if line.startswith("data:"):
                        fields["data"] = line[5:].strip()
                if fields:
                    fields["raw"] = raw
                    self.trace["sse"].append({"frame_hex": raw.hex(), "event": fields.get("event")})
                    if "data" in fields:
                        fields["json"] = json.loads(fields["data"])
                    return fields
        raise AssertionError("timed out waiting for SSE event")

    def close(self):
        errors = []
        if hasattr(self, "sse_response"):
            try:
                self.sse_response.close()
            except Exception as error:
                errors.append(f"SSE close: {type(error).__name__}: {error}")
        if self.proc and self.proc.poll() is None:
            try:
                self.command({"id": "cleanup-close", "op": "close"})
                self.proc.wait(timeout=10)
            except Exception as error:
                errors.append(f"server close: {type(error).__name__}: {error}")
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=3)
        if self.proc:
            try:
                if self.reader:
                    self.reader.join(timeout=2)
                    if self.reader.is_alive():
                        errors.append("stdout reader did not terminate")
                self.proc.stdout.close()
                self.proc.stderr.close()
            except Exception as error:
                errors.append(f"pipe close: {type(error).__name__}: {error}")
            if self.proc.returncode not in (0, None):
                errors.append(f"server exited with status {self.proc.returncode}")
        elif self.reader:
            self.reader.join(timeout=2)
            if self.reader.is_alive():
                errors.append("stdout reader did not terminate")
        if self.reader_error:
            errors.append(f"stdout reader: {type(self.reader_error).__name__}: {self.reader_error}")
        if self.provider:
            self.trace["provider"] = [
                {
                    "request_body_hex": item.hex(),
                    "response_body_hex": self.provider.responses[index].hex() if index < len(self.provider.responses) else None,
                }
                for index, item in enumerate(self.provider.requests)
            ]
            try:
                if self.provider_thread and self.provider_thread.is_alive():
                    self.provider.shutdown()
                self.provider.server_close()
            except Exception as error:
                errors.append(f"provider close: {type(error).__name__}: {error}")
        if self.provider_thread and self.provider_thread.is_alive():
            self.provider_thread.join(timeout=2)
            if self.provider_thread.is_alive():
                errors.append("provider thread did not terminate")
        self.trace["cleanup"] = {
            "server_exit": self.proc.returncode if self.proc else None,
            "reader_error": f"{type(self.reader_error).__name__}: {self.reader_error}" if self.reader_error else None,
            "errors": errors,
            "stdout_lines": self.lines,
        }
        try:
            self.artifact.write_text(json.dumps(self.trace, ensure_ascii=True, separators=(",", ":")))
        finally:
            self.root.cleanup()
        if errors:
            raise AssertionError("owned HTTP harness cleanup failed: " + "; ".join(errors))


class NativeInstructionsHTTP(unittest.TestCase):
    def setUp(self):
        self.server = NativeServer()

    def tearDown(self):
        self.server.close()

    def create(self, session="s"):
        status, _, raw, reply = self.server.command({"id": "create-" + session, "op": "session.create", "sessionID": session})
        self.assertEqual(status, 200, raw)
        self.assertEqual(reply, {"id": "create-" + session, "ok": True, "result": {"sessionID": session}})

    def put_raw(self, key, value_raw, request_id="put"):
        raw = b'{"id":"' + request_id.encode() + b'","op":"session.instructions.entry.put","sessionID":"s","key":"' + key.encode() + b'","value":' + value_raw + b'}'
        self.assert_request_under_body_limit(raw)
        return self.server.command({}, raw=raw)

    def assert_request_under_body_limit(self, raw):
        self.assertLessEqual(len(raw), 1048576)

    def wait_for_terminal(self, item_id):
        while True:
            event = self.server.next_event()
            if event.get("event", "").startswith("execution."):
                payload = event.get("json", {})
                self.assertEqual(payload.get("sessionID"), "s")
                self.assertEqual(payload.get("itemID"), item_id)
                if event["event"] in ("execution.completed", "execution.failed", "execution.interrupted"):
                    self.assertEqual(event["event"], "execution.completed", event)
                    return event

    def provider_system_contents(self, request_bytes):
        request = json.loads(request_bytes.decode("utf-8"))
        contents = []
        for message in request["messages"]:
            if message.get("role") != "system":
                continue
            content = message.get("content")
            if isinstance(content, str):
                contents.append(content)
                continue
            if isinstance(content, list):
                contents.extend(part["text"] for part in content if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str))
        return contents

    def test_entry_crud_utf16_and_json_boundaries(self):
        self.create()
        values = [
            ("unicode.high", b'"\\ud800"', "\ud800"),
            ("unicode.low", b'"\\udfff"', "\udfff"),
            ("unicode.pair", b'"\\ud83d\\ude00"', "😀"),
            ("unicode.literal", b'"\\\\ud800"', "\\ud800"),
            ("unicode.nested", b'{"z":["\\ud800",{"\\udfff":"\\ud83d\\ude00"}],"a":1}', {"z": ["\ud800", {"\udfff": "😀"}], "a": 1}),
            ("number.zero", b'-0', 0),
            ("number.round", b'9007199254740993', 9007199254740992),
        ]
        for key, encoded, expected in values:
            with self.subTest(key=key):
                status, _, raw, reply = self.put_raw(key, encoded, "id-" + key)
                self.assertEqual(status, 200, raw)
                self.assertEqual(reply, {"id": "id-" + key, "ok": True, "result": None})
                status, _, raw, listed = self.server.command({"id": "list-" + key, "op": "session.instructions.entry.list", "sessionID": "s"})
                self.assertEqual(status, 200, raw)
                self.assertEqual(next(item["value"] for item in listed["result"] if item["key"] == key), expected)

        for invalid in (b'1e400', b'01', b'1.', b'--1', b'{"x":1,,}'):
            status, _, raw, reply = self.put_raw("number.bad", invalid, "invalid")
            self.assertEqual(status, 400, raw)
            self.assertEqual(reply["id"], None)
            self.assertFalse(reply["ok"])
        status, _, raw, reply = self.server.command({"id": "bad-key", "op": "session.instructions.entry.put", "sessionID": "s", "key": "Bad Key", "value": 1})
        self.assertEqual((status, reply["id"], reply["ok"]), (400, "bad-key", False), raw)
        status, _, raw, reply = self.server.command({"id": "missing", "op": "session.instructions.entry.list", "sessionID": "absent"})
        self.assertEqual((status, reply["id"], reply["error"]["code"]), (404, "missing", "NOT_FOUND"), raw)

        ordered = self.server.command({"id": "list-order", "op": "session.instructions.entry.list", "sessionID": "s"})[3]["result"]
        self.assertEqual([item["key"] for item in ordered], sorted(item["key"] for item in ordered))
        self.assertEqual(self.server.command({"id": "remove", "op": "session.instructions.entry.remove", "sessionID": "s", "key": "unicode.high"})[0], 200)
        self.assertEqual(self.server.command({"id": "absent-remove", "op": "session.instructions.entry.remove", "sessionID": "s", "key": "unicode.high"})[3]["result"], None)
        self.create("other")
        other = self.server.command({"id": "other-list", "op": "session.instructions.entry.list", "sessionID": "other"})[3]["result"]
        self.assertEqual(other, [])

    def test_compact_value_byte_limits_include_key_growth_and_rejection_is_atomic(self):
        self.create()
        object_prefix = b'{"'
        object_suffix = b'":null}'
        accepted_key_size = 262144 - len(object_prefix) - len(object_suffix)
        for name, accepted, rejected in (
            ("string", b'"' + b"x" * 262142 + b'"', b'"' + b"x" * 262143 + b'"'),
            ("object", object_prefix + b"k" * accepted_key_size + object_suffix,
             object_prefix + b"k" * (accepted_key_size + 1) + object_suffix),
        ):
            with self.subTest(kind=name):
                accepted_bytes = len(accepted)
                rejected_bytes = len(rejected)
                self.assertEqual(accepted_bytes, 262144)
                self.assertEqual(rejected_bytes, 262145)
                status, _, raw, reply = self.put_raw("limit." + name, accepted, "limit-ok")
                self.assertEqual(status, 200, raw)
                self.assertTrue(reply["ok"])
                status, _, raw, reply = self.put_raw("limit." + name, rejected, "limit-bad")
                self.assertEqual((status, reply["id"], reply["error"]["code"]), (413, "limit-bad", "LIMIT_EXCEEDED"), raw)
                listed = self.server.command({"id": "limit-list", "op": "session.instructions.entry.list", "sessionID": "s"})[3]["result"]
                prior = next(item["value"] for item in listed if item["key"] == "limit." + name)
                self.assertEqual(json.dumps(prior, ensure_ascii=False, separators=(",", ":")).encode(), accepted)

        emoji = "😀".encode("utf-8")
        escaped_emoji = b"\\ud83d\\ude00"
        string_fixed = b'"'
        string_tail = b'"'
        string_ascii_size = 262144 - len(string_fixed) - len(emoji) - len(string_tail)
        object_fixed = b'{"'
        object_tail = b'":null}'
        object_ascii_size = 262144 - len(object_fixed) - len(emoji) - len(object_tail)
        emoji_cases = (
            ("emoji-string", string_fixed + escaped_emoji + b"x" * string_ascii_size + string_tail,
             string_fixed + emoji + b"x" * string_ascii_size + string_tail,
             string_fixed + escaped_emoji + b"x" * (string_ascii_size + 1) + string_tail,
             string_fixed + emoji + b"x" * (string_ascii_size + 1) + string_tail),
            ("emoji-key", object_fixed + escaped_emoji + b"k" * object_ascii_size + object_tail,
             object_fixed + emoji + b"k" * object_ascii_size + object_tail,
             object_fixed + escaped_emoji + b"k" * (object_ascii_size + 1) + object_tail,
             object_fixed + emoji + b"k" * (object_ascii_size + 1) + object_tail),
        )
        for name, accepted_raw, accepted_normalized, rejected_raw, rejected_normalized in emoji_cases:
            with self.subTest(kind=name):
                self.assertEqual(len(accepted_normalized), 262144)
                self.assertEqual(len(rejected_normalized), 262145)
                self.assertGreater(len(accepted_raw), len(accepted_normalized))
                self.assertGreater(len(rejected_raw), len(rejected_normalized))
                self.assertLessEqual(len(b'{"id":"emoji-boundary","op":"session.instructions.entry.put","sessionID":"s","key":"limit.' + name.encode() + b'","value":' + accepted_raw + b'}'), 1048576)
                status, _, raw, reply = self.put_raw("limit." + name, accepted_raw, "emoji-boundary")
                self.assertEqual(status, 200, raw)
                self.assertTrue(reply["ok"])
                status, _, raw, reply = self.put_raw("limit." + name, rejected_raw, "emoji-too-large")
                self.assertEqual((status, reply["id"], reply["error"]["code"]), (413, "emoji-too-large", "LIMIT_EXCEEDED"), raw)
                listed = self.server.command({"id": "emoji-list", "op": "session.instructions.entry.list", "sessionID": "s"})[3]["result"]
                prior = next(item["value"] for item in listed if item["key"] == "limit." + name)
                self.assertEqual(json.dumps(prior, ensure_ascii=False, separators=(",", ":")).encode(), accepted_normalized)

    def test_instructions_observation_updates_history_and_leaves_unchanged_revision(self):
        self.create()
        connected = self.server.sse()
        self.assertEqual((connected["event"], connected["json"]), ("connected", {"protocol": "m2b/2"}))
        self.server.command({"id": "put-first", "op": "session.instructions.entry.put", "sessionID": "s", "key": "test", "value": "alpha"})
        self.server.command({"id": "prompt-first", "op": "session.prompt", "sessionID": "s", "itemID": "item-first", "text": "first", "resume": True})
        first_events = []
        initial = None
        terminal = None
        while terminal is None:
            event = self.server.next_event()
            first_events.append(event)
            if event["event"] == "instructions.updated":
                self.assertEqual(event["json"].get("sessionID"), "s")
                self.assertIsNone(initial)
                initial = event["json"]
            if event["event"].startswith("execution.") and event["event"] in ("execution.completed", "execution.failed", "execution.interrupted"):
                self.assertEqual(event["json"].get("sessionID"), "s")
                self.assertEqual(event["json"].get("itemID"), "item-first")
                self.assertEqual(event["event"], "execution.completed", event)
                terminal = event
        self.assertIsNotNone(initial)
        initial_hash = hashlib.sha256(canonical_value_bytes("alpha")).hexdigest()
        self.assertEqual(initial["revision"], 1)
        self.assertNotIn("text", initial)
        self.assertEqual(initial["delta"]["api/test"], initial_hash)
        self.assertTrue(all(value == "removed" or (len(value) == 64 and all(char in "0123456789abcdef" for char in value)) for value in initial["delta"].values()))
        self.assertEqual(len(self.server.provider.requests), 1)
        baseline_block = '<context key="test">\nalpha\n</context>'
        first_system_contents = self.provider_system_contents(self.server.provider.requests[0])
        self.assertEqual(sum(content.count(baseline_block) for content in first_system_contents), 1)

        lone = "\ud800"
        self.server.command({"id": "put-second", "op": "session.instructions.entry.put", "sessionID": "s", "key": "test", "value": lone})
        self.server.command({"id": "prompt-second", "op": "session.prompt", "sessionID": "s", "itemID": "item-second", "text": "second", "resume": True})
        second_events = []
        changed = None
        terminal = None
        while terminal is None:
            event = self.server.next_event()
            second_events.append(event)
            if event["event"] == "instructions.updated":
                self.assertEqual(event["json"].get("sessionID"), "s")
                self.assertIsNone(changed)
                changed = event["json"]
            if event["event"] in ("execution.completed", "execution.failed", "execution.interrupted"):
                self.assertEqual(event["json"].get("sessionID"), "s")
                self.assertEqual(event["json"].get("itemID"), "item-second")
                self.assertEqual(event["event"], "execution.completed", event)
                terminal = event
        self.assertIsNotNone(changed)
        changed_hash = hashlib.sha256(canonical_value_bytes(lone)).hexdigest()
        self.assertEqual(changed["revision"], 2)
        self.assertEqual(changed["delta"], {"api/test": changed_hash})
        expected_text = 'The context under "test" changed and supersedes the previous value:\n<context key="test">\n' + lone + '\n</context>'
        self.assertEqual(changed["text"], expected_text)
        history = self.server.command({"id": "history", "op": "session.history", "sessionID": "s"})[3]["result"]
        matching = [message for message in history["messages"] if message.get("role") == "system" and message.get("content") == expected_text]
        self.assertEqual(len(matching), 1)
        self.assertIn(lone, matching[0]["content"])
        self.assertEqual(len(self.server.provider.requests), 2)
        second_provider_bytes = self.server.provider.requests[1]
        second_system_contents = self.provider_system_contents(second_provider_bytes)
        normalized_text = expected_text.replace(lone, "\ufffd")
        self.assertEqual(sum(content.count(baseline_block) for content in second_system_contents), 1)
        self.assertEqual(sum(content.count(normalized_text) for content in second_system_contents), 1)
        self.assertFalse(any(0xD800 <= ord(char) <= 0xDFFF for content in second_system_contents for char in content))

        self.server.command({"id": "prompt-third", "op": "session.prompt", "sessionID": "s", "itemID": "item-third", "text": "third", "resume": True})
        observed = []
        terminal = None
        while terminal is None:
            event = self.server.next_event()
            observed.append(event)
            if event["event"] in ("execution.completed", "execution.failed", "execution.interrupted"):
                self.assertEqual(event["json"].get("sessionID"), "s")
                self.assertEqual(event["json"].get("itemID"), "item-third")
                self.assertEqual(event["event"], "execution.completed", event)
                terminal = event
        self.assertFalse(any(event["event"] == "instructions.updated" for event in observed))
        again = self.server.command({"id": "history-again", "op": "session.history", "sessionID": "s"})[3]["result"]
        self.assertEqual(len([message for message in again["messages"] if message.get("role") == "system" and message.get("content") == expected_text]), 1)
        self.assertEqual(len(self.server.provider.requests), 3)
        third_system_contents = self.provider_system_contents(self.server.provider.requests[2])
        self.assertEqual(sum(content.count(baseline_block) for content in third_system_contents), 1)
        self.assertEqual(sum(content.count(normalized_text) for content in third_system_contents), 1)
        self.assertFalse(any(0xD800 <= ord(char) <= 0xDFFF for content in third_system_contents for char in content))


class NativeInstructionsOffHTTP(unittest.TestCase):
    def test_off_mode_known_and_unknown_session_errors(self):
        server = NativeServer(instructions="off")
        try:
            status, _, raw, reply = server.command({"id": "create-off", "op": "session.create", "sessionID": "s"})
            self.assertEqual(status, 200, raw)
            known = server.command({"id": "off-known", "op": "session.instructions.entry.list", "sessionID": "s"})
            self.assertEqual((known[0], known[3]["id"], known[3]["error"]["code"]), (400, "off-known", "INVALID_REQUEST"), known[2])
            unknown = server.command({"id": "off-unknown", "op": "session.instructions.entry.list", "sessionID": "absent"})
            self.assertEqual((unknown[0], unknown[3]["id"], unknown[3]["error"]["code"]), (404, "off-unknown", "NOT_FOUND"), unknown[2])
        finally:
            server.close()


if __name__ == "__main__":
    unittest.main()
