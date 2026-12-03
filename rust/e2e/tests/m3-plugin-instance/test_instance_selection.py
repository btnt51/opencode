"""Public HTTP coverage for location-scoped plugin instance selection."""

import http.client
import json
import os
import queue
import select
import shutil
import subprocess
import tempfile
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading


TOKEN = "m3-plugin-instance-token-0123456789-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
HERE = Path(__file__).resolve().parent
BIN = os.environ.get("OPENCODE_RUST_BIN")
BUN = os.environ.get("OPENCODE_BUN")
BRIDGE = os.environ.get("OPENCODE_BRIDGE_HOST")
PLUGIN_ROOT = os.environ.get("OPENCODE_TEST_PLUGIN_ROOT")
EFFECT_ROOT = os.environ.get("OPENCODE_TEST_EFFECT_ROOT")


class Provider:
    def __init__(self, mode):
        self.mode = mode
        self.seen = []
        self.expected = queue.Queue()
        self.active = None
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args):
                pass

            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                request = json.loads(self.rfile.read(size))
                with owner.lock:
                    if owner.active is None:
                        owner.active = owner.expected.get(timeout=5)
                        owner.active["physical"] = 0
                    owner.active["physical"] += 1
                    active = owner.active
                    physical = active["physical"]
                entry = (active["sessionID"], request, physical)
                owner.seen.append(entry)
                if owner.mode == "promise" and physical == 1:
                    body = b'{"error":{"message":"fixture busy"}}'
                    self.send_response(503)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("x-should-retry", "false")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if owner.mode == "promise":
                    receipt_path = active["directory"] / "instance-retry.jsonl"
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        lines = receipt_path.read_text().splitlines() if receipt_path.exists() else []
                        if len(lines) > active["baseline"]:
                            receipt = lines[active["baseline"]]
                            break
                        time.sleep(0.01)
                    else:
                        self.send_error(504, "fixture did not observe the public retry hook")
                        return
                    receipt_fields = json.loads(receipt)
                else:
                    receipt_fields = {
                        "x-fixture-location": self.headers.get("x-fixture-location"),
                        "x-fixture-key": self.headers.get("x-fixture-key"),
                        "x-fixture-instance": self.headers.get("x-fixture-instance"),
                        "x-fixture-count": self.headers.get("x-fixture-count"),
                    }
                    receipt = json.dumps(receipt_fields, separators=(",", ":"))
                owner.active = None
                owner.responses.append((active["sessionID"], receipt_fields, receipt))
                events = [
                    {"choices": [{"index": 0, "delta": {"content": receipt}, "finish_reason": None}]},
                    {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
                ]
                body = b"".join(b"data: " + json.dumps(event).encode() + b"\n\n" for event in events)
                body += b"data: [DONE]\n\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.responses = []

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def expect(self, session_id, directory, baseline):
        self.expected.put({"sessionID": session_id, "directory": directory, "baseline": baseline})


class Server:
    def __init__(self, profile, provider):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-plugin-instance-")
        self.root = Path(self.temp.name)
        self.a = self.root / "A"
        self.b = self.root / "B"
        self.a.mkdir()
        self.b.mkdir()
        self.db = self.root / "state.sqlite"
        self.locations = self.root / "locations.json"
        self.locations.write_text(json.dumps({
            "version": 1,
            "locations": [{"directory": str(self.a)}, {"directory": str(self.b)}],
        }))

        fixture_dir = self.root / "fixtures"
        fixture_dir.mkdir()
        for name in ("alpha.ts", "beta.ts", "alpha-effect.ts", "beta-effect.ts"):
            shutil.copyfile(HERE / "fixtures" / name, fixture_dir / name)
        self.alpha = fixture_dir / ("alpha-effect.ts" if profile == "effect" else "alpha.ts")
        self.beta = fixture_dir / ("beta-effect.ts" if profile == "effect" else "beta.ts")

        node_modules = self.root / "node_modules"
        scope = node_modules / "@opencode"
        scope.mkdir(parents=True)
        os.symlink(PLUGIN_ROOT, scope / "plugin", target_is_directory=True)
        os.symlink(EFFECT_ROOT, node_modules / "effect", target_is_directory=True)

        self.env = os.environ.copy()
        self.env.update({
            "OPENCODE_RUST_HTTP_TOKEN": TOKEN,
            "OPENCODE_TEST_PLUGIN_ROOT": PLUGIN_ROOT,
            "OPENCODE_TEST_EFFECT_ROOT": EFFECT_ROOT,
        })
        self.process = subprocess.Popen(
            [
                BIN, "serve", "--db", str(self.db), "--directory", str(self.a),
                "--locations-config", str(self.locations), "--base-url", provider.url,
                "--model", "fixture", "--bun", BUN, "--host", BRIDGE, "--port", "0",
                "--step-accounting", "logical", "--max-steps", "1", "--tool-policy", "none",
            ],
            cwd=self.root,
            env=self.env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        readable, _, _ = select.select([self.process.stdout], [], [], 70)
        if not readable:
            self.stop()
            raise TimeoutError("HTTP service readiness exceeded the public startup bound")
        ready = json.loads(self.process.stdout.readline())
        if ready.get("protocol") != "m2b/2":
            self.stop()
            raise AssertionError("HTTP readiness must advertise m2b/2")
        self.base = ready["url"]
        self.port = int(self.base.rsplit(":", 1)[1])
        self.next_request = 1

    def command(self, operation, **fields):
        ident = f"instance-{self.next_request}"
        self.next_request += 1
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=70)
        connection.request(
            "POST",
            "/experimental/m2/command",
            body=json.dumps({"id": ident, "op": operation, **fields}).encode(),
            headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
        )
        response = connection.getresponse()
        body = json.loads(response.read())
        connection.close()
        if response.status != 200:
            raise AssertionError(f"public {operation} returned HTTP {response.status}")
        if body.get("id") != ident or body.get("ok") is not True:
            raise AssertionError(f"public {operation} did not return its request id and success status")
        return body

    def create(self, session_id, directory, plugin_path, mode):
        reply = self.command(
            "session.create",
            sessionID=session_id,
            location={"directory": str(directory)},
            plugins={"mode": mode, "paths": [str(plugin_path)]},
        )
        if reply.get("result") != {"sessionID": session_id}:
            raise AssertionError("public session.create returned an unexpected session identity")
        return reply

    def prompt(self, session_id, item_id, text):
        reply = self.command("session.prompt", sessionID=session_id, itemID=item_id, text=text)
        if reply.get("result") != {"sessionID": session_id, "itemID": item_id}:
            raise AssertionError("public session.prompt returned unexpected session or item identities")
        self.command("session.awaitIdle", sessionID=session_id)
        history = self.command("session.history", sessionID=session_id)["result"]
        return reply, history

    def stop(self):
        if getattr(self, "process", None) and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        if getattr(self, "process", None) and self.process.stdout:
            self.process.stdout.close()
        self.temp.cleanup()


class InstanceSelectionTests(unittest.TestCase):
    def test_normal_sessions_select_and_reuse_location_scoped_plugin_instances(self):
        for profile in ("promise", "effect"):
            with self.subTest(profile=profile):
                provider = Provider(profile)
                server = None
                try:
                    server = Server(profile, provider)
                    cases = [
                        ("A1", server.a, server.alpha, 1, "A1 first"),
                        ("B1", server.b, server.alpha, 1, "B1 first"),
                        ("A1", server.a, server.alpha, 2, "A1 second"),
                        ("A2", server.a, server.alpha, 3, "A2 first"),
                        ("A3", server.a, server.beta, 1, "A3 first"),
                    ]
                    sessions = set()
                    for session_id, directory, plugin_path, expected_count, text in cases:
                        if session_id not in sessions:
                            server.create(session_id, directory, plugin_path, profile)
                            sessions.add(session_id)
                        self._prompt_and_assert(server, provider, profile, session_id, directory,
                                                plugin_path, expected_count, text)

                    server.create("A1", server.a, server.beta, profile)
                    self._prompt_and_assert(server, provider, profile, "A1", server.a,
                                            server.alpha, 4, "A1 third")
                    self.assertEqual(len(provider.seen), 12 if profile == "promise" else 6)
                    if profile == "promise":
                        fields = [entry[1] for entry in provider.responses]
                        self.assertEqual([item["key"] for item in fields],
                                         ["alpha", "alpha", "alpha", "alpha", "beta", "alpha"])
                        self.assertEqual([item["count"] for item in fields], [1, 1, 2, 3, 1, 4])
                        self.assertEqual(fields[0]["activation"], fields[2]["activation"])
                        self.assertEqual(fields[0]["activation"], fields[3]["activation"])
                        self.assertEqual(fields[0]["activation"], fields[5]["activation"])
                        self.assertNotEqual(fields[0]["activation"], fields[1]["activation"])
                        self.assertNotEqual(fields[0]["activation"], fields[4]["activation"])
                    else:
                        fields = [entry[1] for entry in provider.responses]
                        self.assertEqual([item["x-fixture-key"] for item in fields],
                                         ["alpha", "alpha", "alpha", "alpha", "beta", "alpha"])
                        self.assertEqual([item["x-fixture-count"] for item in fields],
                                         ["1", "1", "2", "3", "1", "4"])
                        self.assertEqual(fields[0]["x-fixture-instance"], fields[2]["x-fixture-instance"])
                        self.assertEqual(fields[0]["x-fixture-instance"], fields[3]["x-fixture-instance"])
                        self.assertEqual(fields[0]["x-fixture-instance"], fields[5]["x-fixture-instance"])
                        self.assertNotEqual(fields[0]["x-fixture-instance"], fields[1]["x-fixture-instance"])
                        self.assertNotEqual(fields[0]["x-fixture-instance"], fields[4]["x-fixture-instance"])
                finally:
                    if server:
                        server.stop()
                    provider.close()

    def _prompt_and_assert(self, server, provider, profile, session_id, directory,
                           plugin_path, expected_count, text):
        item_id = f"item-{session_id}-{expected_count}"
        retry_path = directory / "instance-retry.jsonl"
        before_lines = retry_path.read_text().splitlines() if retry_path.exists() else []
        provider.expect(session_id, directory, len(before_lines))
        before_requests = len(provider.seen)
        prompt_reply, history = server.prompt(session_id, item_id, text)
        self.assertEqual(prompt_reply.get("result"), {"sessionID": session_id, "itemID": item_id})
        self.assertEqual(history.get("lastExecution", {}).get("status"), "completed")
        self.assertEqual(history.get("lastExecution", {}).get("itemID"), item_id)
        self.assertEqual(history.get("lastExecution", {}).get("steps"), 1)
        self.assertEqual(history.get("lastExecution", {}).get("physicalAttempts"),
                         2 if profile == "promise" else 1)
        user = next(message for message in reversed(history["messages"])
                    if message.get("role") == "user")
        self.assertEqual(user.get("content"), text)
        assistant = next(message for message in reversed(history["messages"])
                         if message.get("role") == "assistant")
        session, request, physical = provider.seen[-1]
        self.assertEqual(session, session_id)
        self.assertEqual(physical, 2 if profile == "promise" else 1)
        attempts = provider.seen[before_requests:]
        self.assertEqual([entry[2] for entry in attempts], [1, 2] if profile == "promise" else [1])
        _, fields, receipt = provider.responses[-1]
        if profile == "promise":
            after_lines = retry_path.read_text().splitlines()
            self.assertEqual(len(after_lines), len(before_lines) + 1)
            self.assertEqual(receipt, after_lines[-1])
            self.assertEqual(fields["location"], str(directory))
            self.assertEqual(fields["sessionID"], session_id)
            self.assertEqual(fields["key"], "beta" if plugin_path.name.startswith("beta") else "alpha")
            self.assertEqual(fields["count"], expected_count)
            self.assertIsInstance(fields["attempt"], int)
            self.assertTrue(fields["activation"])
        else:
            self.assertEqual(fields["x-fixture-location"], str(directory))
            self.assertEqual(fields["x-fixture-key"], "beta" if plugin_path.name.startswith("beta") else "alpha")
            self.assertTrue(fields["x-fixture-instance"])
            self.assertEqual(fields["x-fixture-count"], str(expected_count))
        self.assertEqual(assistant.get("content"), receipt)
        self.assertEqual(json.loads(assistant["content"]), fields)
        self.assertIn("messages", request)


if __name__ == "__main__":
    unittest.main()
