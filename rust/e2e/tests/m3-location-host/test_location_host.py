"""Public HTTP checks for configured Session locations."""

import json
import os
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


RUST_DIR = Path(__file__).resolve().parents[3]


class ScriptedProvider:
    def __init__(self):
        self.requests = []
        self.call_ids = []
        self.tool_calls = False
        self.hold = None
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                owner.requests.append(payload)
                if owner.hold is not None:
                    owner.hold.set()
                    owner.release.wait(15)
                messages = payload.get("messages", [])
                if owner.tool_calls and messages[-1].get("role") != "tool":
                    call_id = "location-read-" + str(len(owner.requests))
                    owner.call_ids.append(call_id)
                    delta = {"tool_calls": [{"index": 0, "id": call_id, "type": "function",
                                               "function": {"name": "read", "arguments": "{\"path\":\"marker.txt\"}"}}]}
                    finish = "tool_calls"
                else:
                    delta = {"role": "assistant", "content": "plain provider response"}
                    finish = "stop"
                rows = [{"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                        {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]}]
                body = b"".join(b"data: " + json.dumps(row).encode() + b"\n\n" for row in rows) + b"data: [DONE]\n\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.release = threading.Event()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"

    def close(self):
        self.release.set()
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)


class LocationServer:
    def __init__(self, root, provider, manifest=None, extra=(), *, directory=None, binary=None,
                 profile=None, db=None):
        self.root = Path(root)
        self.profile = Path(profile) if profile is not None else self.root / "profile"
        self.profile.mkdir(parents=True, exist_ok=True)
        self.db = Path(db) if db is not None else self.profile / "state.sqlite"
        self.token = "location_test_" + uuid.uuid4().hex
        self.provider = provider
        env = os.environ.copy()
        env.update({
            "OPENCODE_RUST_HTTP_TOKEN": self.token,
            "OPENCODE_TEST_HOME": str(self.profile / "home"),
            "XDG_CONFIG_HOME": str(self.profile / "config"),
            "XDG_DATA_HOME": str(self.profile / "data"),
            "XDG_STATE_HOME": str(self.profile / "state"),
        })
        env.pop("OPENROUTER_API_KEY", None)
        args = [
            binary or os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(self.db),
            "--directory", str(directory or self.root / "A"), "--base-url", provider.url,
            "--model", "fixture-default", "--bun", os.environ["OPENCODE_BUN"],
            "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0",
            "--step-accounting", "logical", "--max-steps", "3", "--tool-policy", "none",
        ]
        if manifest is not None:
            args.extend(["--locations-config", str(manifest)])
        args.extend(extra)
        self.process = subprocess.Popen(args, cwd=RUST_DIR, env=env, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        self.base = self._ready()

    def _ready(self):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise AssertionError("server exited before public ready response")
            line = self.process.stdout.readline()
            if line:
                record = json.loads(line)
                if record.get("event") == "ready" and record.get("url"):
                    return record["url"].rstrip("/")
        raise AssertionError("server did not emit a public ready response")

    def command(self, operation, ident, **fields):
        body = {"id": ident, "op": operation, **fields}
        request = Request(self.base + "/experimental/m2/command", data=json.dumps(body).encode(),
                          headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=8) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    def close(self):
        if self.process.poll() is None:
            try:
                self.command("close", "location-close")
                self.process.wait(timeout=3)
            except Exception:
                self.process.send_signal(signal.SIGTERM)
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=3)
        if self.process.stdout:
            self.process.stdout.close()


def manifest(path, locations):
    path.write_text(json.dumps({"version": 1, "locations": locations}))
    return path


def failed_startup(root, provider, manifest_path, *, extra=(), profile=None, db=None):
    profile = Path(profile) if profile is not None else Path(root) / "profile-failed"
    profile.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.update({"OPENCODE_RUST_HTTP_TOKEN": "location_test_" + uuid.uuid4().hex,
                "OPENCODE_TEST_HOME": str(profile / "home"), "XDG_CONFIG_HOME": str(profile / "config"),
                "XDG_DATA_HOME": str(profile / "data"), "XDG_STATE_HOME": str(profile / "state")})
    env.pop("OPENROUTER_API_KEY", None)
    result = subprocess.run([
        os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(db or profile / "state.sqlite"),
        "--directory", str(Path(root) / "A"), "--locations-config", str(manifest_path),
        "--base-url", provider.url, "--model", "fixture-default", "--bun", os.environ["OPENCODE_BUN"],
        "--host", os.environ["OPENCODE_BRIDGE_HOST"], "--port", "0", "--step-accounting", "logical",
        "--max-steps", "3", "--tool-policy", "none", *extra,
    ], cwd=RUST_DIR, env=env, capture_output=True, text=True, timeout=30)
    return result


def session(server, session_id, location=None):
    fields = {"sessionID": session_id}
    if location is not None:
        fields["location"] = location
    status, result = server.command("session.create", "create-" + session_id, **fields)
    if status != 200 or not result.get("ok"):
        raise AssertionError("public session.create did not succeed")
    if result.get("id") != "create-" + session_id:
        raise AssertionError("session.create response did not preserve its request ID")
    return result["result"]["sessionID"]


def prompt(server, session_id, item_id, text):
    status, result = server.command("session.prompt", "prompt-" + item_id,
                                    sessionID=session_id, itemID=item_id, text=text)
    if status != 200 or not result.get("ok"):
        raise AssertionError("public session.prompt did not succeed")
    if result.get("id") != "prompt-" + item_id or result.get("result", {}).get("itemID") != item_id:
        raise AssertionError("session.prompt response did not preserve request and item IDs")


def idle(server, session_id):
    status, result = server.command("session.awaitIdle", "idle-" + session_id, sessionID=session_id)
    if status != 200 or not result.get("ok"):
        raise AssertionError("public session.awaitIdle did not succeed")
    if result.get("id") != "idle-" + session_id:
        raise AssertionError("session.awaitIdle response did not preserve its request ID")


class LocationHostTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="m3-location-host-")
        self.root = Path(self.temporary.name)
        (self.root / "A").mkdir()
        (self.root / "B").mkdir()
        self.provider = ScriptedProvider()
        self.server = None

    def tearDown(self):
        if self.server is not None:
            self.server.close()
        self.provider.close()
        self.temporary.cleanup()

    def test_configured_locations_route_model_and_survive_reopen(self):
        alias_b = self.root / "alias-B"
        alias_b.symlink_to(self.root / "B", target_is_directory=True)
        config = manifest(self.root / "profile-locations.json", [
            {"directory": str(self.root / "A"), "model": "fixture-A", "toolPolicy": "read"},
            {"directory": str(alias_b), "model": "fixture-B", "toolPolicy": "question"},
        ])
        self.server = LocationServer(self.root, self.provider, config)
        self.assertEqual(session(self.server, "sA"), "sA")
        self.assertEqual(session(self.server, "sB", {"directory": str(alias_b)}), "sB")
        repeated = self.server.command("session.create", "create-sB-again", sessionID="sB",
                                       location={"directory": str(self.root / "A")})
        self.assertEqual(repeated[0], 200)
        self.assertEqual(repeated[1].get("id"), "create-sB-again")
        self.assertEqual(repeated[1].get("result", {}).get("sessionID"), "sB")
        for session_id, item_id, text, model, tools in (("sA", "a1", "A first", "fixture-A", ["read"]),
                                                        ("sB", "b1", "B first", "fixture-B", ["question"]),
                                                        ("sA", "a2", "A second", "fixture-A", ["read"])):
            prompt(self.server, session_id, item_id, text)
            idle(self.server, session_id)
            self.assertEqual(self.provider.requests[-1]["model"], model)
            self.assertEqual([tool["function"]["name"] for tool in self.provider.requests[-1].get("tools", [])], tools)
            history_status, history = self.server.command("session.history", "history-" + item_id,
                                                          sessionID=session_id)
            self.assertEqual(history_status, 200)
            self.assertTrue(history.get("ok"))
            self.assertEqual(history.get("id"), "history-" + item_id)
            self.assertTrue(any(message.get("itemID") == item_id or message.get("id") == item_id
                                for message in history["result"]["messages"]))
            self.assertEqual(history["result"]["lastExecution"]["status"], "completed")
            self.assertEqual(history["result"]["messages"][-1].get("content"), "plain provider response")
        self.assertEqual([request["model"] for request in self.provider.requests], ["fixture-A", "fixture-B", "fixture-A"])
        self.assertTrue(all(not any(message.get("role") == "tool" for message in request.get("messages", []))
                            for request in self.provider.requests))
        status, history = self.server.command("session.history", "history-sB", sessionID="sB")
        self.assertEqual(status, 200)
        self.assertTrue(history.get("ok"))
        saved_db = self.server.db
        saved_profile = self.server.profile
        self.server.close()
        alias_b.unlink()
        canonical = manifest(self.root / "profile-locations-canonical.json", [
            {"directory": str(self.root / "A"), "model": "fixture-A", "toolPolicy": "read"},
            {"directory": str(self.root / "B"), "model": "fixture-B", "toolPolicy": "question"},
        ])
        self.server = LocationServer(self.root, self.provider, canonical, db=saved_db, profile=saved_profile)
        prompt(self.server, "sB", "b2", "B after reopen")
        idle(self.server, "sB")
        self.assertEqual(self.provider.requests[-1]["model"], "fixture-B")
        self.assertEqual([tool["function"]["name"] for tool in self.provider.requests[-1].get("tools", [])], ["question"])
        status, history = self.server.command("session.history", "history-b2", sessionID="sB")
        self.assertEqual(status, 200)
        self.assertEqual(history["result"]["lastExecution"]["status"], "completed")
        self.assertEqual(history["result"]["messages"][-1].get("content"), "plain provider response")

    def test_location_permissions_are_applied_to_their_own_directory(self):
        (self.root / "A" / "marker.txt").write_text("ONLY_A")
        (self.root / "B" / "marker.txt").write_text("ONLY_B")
        permission_a = self.root / "permission-A.json"
        permission_b = self.root / "permission-B.json"
        permission_a.write_text(json.dumps({"projectID": "owned-A", "agentRules": [
            {"action": "read", "resource": "marker.txt", "effect": "deny"},
        ]}))
        permission_b.write_text(json.dumps({"projectID": "owned-B", "agentRules": [
            {"action": "read", "resource": "marker.txt", "effect": "allow"},
        ]}))
        config = manifest(self.root / "locations.json", [
            {"directory": str(self.root / "A"), "toolPolicy": "read", "permissionConfig": str(permission_a)},
            {"directory": str(self.root / "B"), "toolPolicy": "read", "permissionConfig": str(permission_b)},
        ])
        self.provider.tool_calls = True
        self.server = LocationServer(self.root, self.provider, config)
        session(self.server, "sA")
        session(self.server, "sB", {"directory": str(self.root / "B")})
        snapshots = {path: path.read_bytes() for path in (self.root / "A" / "marker.txt", self.root / "B" / "marker.txt")}
        denial_calls = []
        for session_id, item_id in (("sA", "deny-1"), ("sB", "allow-1"), ("sA", "deny-2")):
            prompt(self.server, session_id, item_id, "read marker.txt")
            idle(self.server, session_id)
            expected_request_count = {"deny-1": 2, "allow-1": 4, "deny-2": 6}[item_id]
            self.assertEqual(len(self.provider.requests), expected_request_count)
            status, history = self.server.command("session.history", "history-" + item_id, sessionID=session_id)
            self.assertEqual(status, 200)
            self.assertTrue(history.get("ok"))
            self.assertEqual(history["result"]["lastExecution"]["status"], "completed")
            self.assertEqual(history["result"]["messages"][-1].get("content"), "plain provider response")
            tool_messages = [message for message in history["result"]["messages"] if message.get("role") == "tool"]
            self.assertTrue(tool_messages)
            call_index = {"deny-1": 0, "allow-1": 1, "deny-2": 2}[item_id]
            call_id = self.provider.call_ids[call_index]
            tool_result = next(message for message in reversed(tool_messages)
                               if message.get("tool_call_id") == call_id)
            context = self.provider.requests[expected_request_count - 1].get("messages", [])
            context_result = next(message for message in context
                                  if message.get("role") == "tool" and message.get("tool_call_id") == call_id)
            self.assertEqual(tool_result.get("tool_call_id"), call_id)
            self.assertEqual(tool_result.get("name"), "read")
            if session_id == "sA":
                self.assertTrue(tool_result.get("isError"))
                self.assertEqual(tool_result.get("output", {}).get("type"), "error")
                self.assertEqual(tool_result.get("output", {}).get("code"), "PERMISSION_DENIED")
                denial_calls.append(tool_result.get("tool_call_id"))
                self.assertEqual(context_result.get("tool_call_id"), call_id)
                self.assertEqual(json.loads(context_result["content"]), {
                    "error": {"type": "permission.rejected", "message": "Permission denied: read"},
                    "content": [],
                })
                self.assertNotIn("ONLY_A", json.dumps(context))
                self.assertNotIn("ONLY_B", json.dumps(context))
            else:
                self.assertFalse(tool_result.get("isError"))
                self.assertIn("ONLY_B", json.dumps(tool_result))
                self.assertIn("ONLY_B", json.dumps(context_result))
                self.assertNotIn("ONLY_A", json.dumps(context))
        self.assertEqual(len(denial_calls), 2)
        self.assertEqual(len(set(denial_calls)), 2)
        self.assertEqual(len(self.provider.requests), 6)
        self.assertTrue(all(any(tool.get("function", {}).get("name") == "read"
                                for tool in request.get("tools", [])) for request in self.provider.requests))
        self.assertNotIn("ONLY_A", json.dumps(self.provider.requests))
        self.assertIn("ONLY_B", json.dumps(self.provider.requests))
        self.assertEqual(snapshots, {path: path.read_bytes() for path in snapshots})

    def test_resume_joins_held_request_and_unknown_location_is_rejected(self):
        config = manifest(self.root / "locations.json", [
            {"directory": str(self.root / "A")},
            {"directory": str(self.root / "B")},
        ])
        self.server = LocationServer(self.root, self.provider, config)
        session(self.server, "sA")
        self.provider.hold = threading.Event()
        prompt(self.server, "sA", "held", "held request")
        self.assertTrue(self.provider.hold.wait(8))
        with ThreadPoolExecutor(max_workers=2) as pool:
            submitted = [threading.Event(), threading.Event()]

            def resume(index):
                submitted[index].set()
                return self.server.command("session.resume", "resume-A-" + str(index), sessionID="sA")

            futures = [pool.submit(resume, index) for index in range(2)]
            self.assertTrue(all(event.wait(2) for event in submitted))
            time.sleep(0.1)
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline and len(self.provider.requests) < 1:
                time.sleep(0.01)
            self.assertEqual(len(self.provider.requests), 1)
            status, running = self.server.command("session.history", "held-history", sessionID="sA")
            self.assertEqual(status, 200)
            self.assertTrue(running.get("ok"))
            self.assertEqual(running["result"]["lastExecution"]["status"], "running")
            self.assertFalse(any(future.done() for future in futures))
            self.provider.release.set()
            resumed = [future.result(timeout=15) for future in futures]
        self.provider.release.set()
        idle(self.server, "sA")
        self.assertEqual([response[0] for response in resumed], [200, 200])
        self.assertEqual([response[1].get("id") for response in resumed], ["resume-A-0", "resume-A-1"])
        self.assertTrue(all(response[1].get("ok") is True and response[1].get("result") is None
                            for response in resumed))
        self.assertEqual(len(self.provider.requests), 1)
        status, completed = self.server.command("session.history", "completed-history", sessionID="sA")
        self.assertEqual(status, 200)
        self.assertTrue(completed.get("ok"))
        self.assertEqual(completed["result"]["lastExecution"]["status"], "completed")
        self.assertEqual(completed["result"]["lastExecution"]["itemID"], "held")
        status, error = self.server.command("session.create", "bad-directory", sessionID="bad",
                                            location={"directory": str(self.root / "missing")})
        self.assertEqual(status, 400)
        self.assertEqual(error.get("error", {}).get("code"), "INVALID_REQUEST")
        status, unknown = self.server.command("session.history", "unknown-history", sessionID="bad")
        self.assertEqual(status, 404)
        self.assertEqual(unknown.get("error", {}).get("code"), "NOT_FOUND")
        status, empty_wake = self.server.command("session.wake", "wake-empty", sessionID="")
        self.assertEqual(status, 400)
        self.assertEqual(empty_wake.get("error", {}).get("code"), "INVALID_REQUEST")

    def test_invalid_manifest_and_removed_saved_location_fail_at_startup(self):
        duplicate = manifest(self.root / "duplicate.json", [
            {"directory": str(self.root / "A")}, {"directory": str(self.root / "A")},
        ])
        invalid = failed_startup(self.root, self.provider, duplicate)
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("INVALID_ARGUMENTS", invalid.stdout + invalid.stderr)

        unknown_key = manifest(self.root / "unknown-key.json", [
            {"directory": str(self.root / "A"), "unknownKey": True},
        ])
        invalid_key = failed_startup(self.root, self.provider, unknown_key)
        self.assertNotEqual(invalid_key.returncode, 0)
        self.assertIn("INVALID_ARGUMENTS", invalid_key.stdout + invalid_key.stderr)
        tui_compat = failed_startup(self.root, self.provider, manifest(self.root / "tui-compat.json", [
            {"directory": str(self.root / "A")},
        ]), extra=("--tui-compat", "on"))
        self.assertNotEqual(tui_compat.returncode, 0)
        self.assertIn("INVALID_ARGUMENTS", tui_compat.stdout + tui_compat.stderr)
        self.assertEqual(self.provider.requests, [])

        config = manifest(self.root / "locations.json", [
            {"directory": str(self.root / "A")}, {"directory": str(self.root / "B")},
        ])
        self.server = LocationServer(self.root, self.provider, config)
        session(self.server, "saved-B", {"directory": str(self.root / "B")})
        saved_db = self.server.db
        saved_profile = self.server.profile
        self.server.close()
        self.server = None
        reduced = manifest(self.root / "locations-reduced.json", [{"directory": str(self.root / "A")}])
        mismatch = failed_startup(self.root, self.provider, reduced, profile=saved_profile, db=saved_db)
        self.assertNotEqual(mismatch.returncode, 0)
        self.assertIn("DIRECTORY_MISMATCH", mismatch.stdout + mismatch.stderr)
        self.assertEqual(self.provider.requests, [])

    def test_existing_database_opens_with_same_lexical_symlink_directory(self):
        old_binary = os.environ["OPENCODE_LOCATION_OLD_BIN"]
        alias = self.root / "lexical-alias"
        alias.symlink_to(self.root / "A", target_is_directory=True)
        legacy_profile = self.root / "legacy-profile"
        legacy_db = legacy_profile / "state.sqlite"
        legacy = LocationServer(self.root, self.provider, directory=alias, binary=old_binary,
                                profile=legacy_profile, db=legacy_db)
        self.assertEqual(session(legacy, "legacy-session"), "legacy-session")
        legacy.close()
        self.server = LocationServer(self.root, self.provider, directory=alias,
                                     profile=legacy_profile, db=legacy_db)
        status, history = self.server.command("session.history", "legacy-history", sessionID="legacy-session")
        self.assertEqual(status, 200)
        self.assertTrue(history.get("ok"))
        self.assertEqual(history["result"]["sessionID"], "legacy-session")


if __name__ == "__main__":
    unittest.main()
