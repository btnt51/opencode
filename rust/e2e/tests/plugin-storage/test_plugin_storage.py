"""Public JSONL storage checks using local Promise and Effect plugins."""

import hashlib
import http.server
import json
import os
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path


FIXTURE_ROOT = Path(__file__).resolve().parent / "fixtures"
PROBE = {"text": "ключ", "items": [1, True, None], "nested": {"ok": False}}
SHARED = {"text": "ключ", "items": [1, True, None], "nested": {"ok": False}}
SELECTIONS = (
    ("promise-original", "promise", "fixture.storage.shared", False, "promise"),
    ("promise-copy", "promise", "fixture.storage.shared", True, "promise-copy"),
    ("effect-shared", "effect", "fixture.storage.shared", True, "effect"),
    ("effect-other", "effect", "fixture.storage.other", False, "effect-other"),
)
MARKER = Path("/sandbox/markers/storage.jsonl")
PINNED_HASHES = {
    "effect-other/package.json": "7b063c8d0fbeded78bbafb148ed2a4f3ecd13a1d4c71db7f3a33a1878c7c7c8b",
    "effect-other/server.js": "31b422f0a50beaa2d5aa29f6bff68e52288b2055cfc23c000d2ae47192b3b413",
    "effect/package.json": "053bd1f0f67ca2870e7bf4ccf2265e6bb586f9e9d5e2c7c5a4b910fb72aaf55e",
    "effect/server.js": "d36741dc2c0e2ed7b935f9465289d1ebb04ef4406ff09198876b48cfac205935",
    "promise/package.json": "8ee038884762e4c649de2bbe2571dddc86b2a2d9e95cd4be339a4ec65667aa07",
    "promise/server.js": "0e9f166ba68a0ddc46d9f2e5fc24551db94158c8ad3cf47aa3bb192d063825e8",
}


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ChatHandler(http.server.BaseHTTPRequestHandler):
    requests_seen = 0

    def do_POST(self):
        type(self).requests_seen += 1
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if self.path != "/chat/completions":
            self.send_error(404)
            return
        payload = (
            b'data: {"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}\n\n'
            b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
            b"data: [DONE]\n\n"
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        return


class PluginStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-plugin-storage-")
        self.root = Path(self.temp.name)
        self.processes = []
        self.marker = MARKER
        self.owns_marker = False
        self.server = None
        self.server_thread = None
        self.jsonl_process = None
        self.jsonl_selector = None
        self.jsonl_buffer = bytearray()
        self.jsonl_messages = []

    def tearDown(self):
        for process in self.processes:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            if process.poll() is None:
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=3)
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
        if self.server_thread is not None:
            self.server_thread.join(timeout=3)
        if self.owns_marker:
            self.marker.unlink(missing_ok=True)
        self.temp.cleanup()

    def runtime(self):
        env = os.environ.copy()
        binary = env.get("OPENCODE_RUST_BIN")
        bun = env.get("OPENCODE_BUN")
        host = env.get("OPENCODE_BRIDGE_HOST")
        plugin_root = env.get("OPENCODE_TEST_PLUGIN_ROOT")
        effect_root = env.get("OPENCODE_TEST_EFFECT_ROOT")
        for name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun),
                            ("OPENCODE_BRIDGE_HOST", host), ("OPENCODE_TEST_PLUGIN_ROOT", plugin_root),
                            ("OPENCODE_TEST_EFFECT_ROOT", effect_root)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return binary, bun, host, Path(plugin_root), Path(effect_root)

    def snapshot_fixtures(self):
        snapshots = {}
        for path in FIXTURE_ROOT.rglob("*"):
            self.assertFalse(path.is_symlink(), "fixed plugin fixtures must not contain symlinks")
            if path.is_file():
                key = path.relative_to(FIXTURE_ROOT).as_posix()
                self.assertIn(key, PINNED_HASHES, "unexpected fixed plugin fixture file")
                self.assertEqual(file_hash(path), PINNED_HASHES[key], "fixed fixture SHA-256 mismatch")
                snapshots[path] = PINNED_HASHES[key]
        self.assertTrue(snapshots, "fixed plugin fixture snapshot is empty")
        self.assertEqual(set(PINNED_HASHES), {path.relative_to(FIXTURE_ROOT).as_posix() for path in snapshots})
        return snapshots

    def assert_unchanged(self, snapshots):
        for path, digest in snapshots.items():
            self.assertTrue(path.is_file() and not path.is_symlink(), "fixed fixture file changed type")
            self.assertEqual(file_hash(path), digest, "fixed plugin fixture file changed")

    def prepare_plugins(self, workspace, plugin_root, effect_root):
        snapshots = self.snapshot_fixtures()
        source_dirs = {
            "promise": FIXTURE_ROOT / "promise",
            "effect": FIXTURE_ROOT / "effect",
            "effect-other": FIXTURE_ROOT / "effect-other",
        }
        paths = {}
        for name, source in source_dirs.items():
            destination = workspace / "plugins" / name
            destination.mkdir(parents=True)
            for filename in ("package.json", "server.js"):
                (destination / filename).write_bytes((source / filename).read_bytes())
            modules = destination / "node_modules"
            scoped = modules / "@opencode"
            scoped.mkdir(parents=True)
            (scoped / "plugin").symlink_to(plugin_root, target_is_directory=True)
            (modules / "effect").symlink_to(effect_root, target_is_directory=True)
            paths[name] = destination.resolve()
        paths["promise-copy"] = workspace / "plugins" / "promise-copy"
        paths["promise-copy"].mkdir(parents=True)
        for filename in ("package.json", "server.js"):
            (paths["promise-copy"] / filename).write_bytes((source_dirs["promise"] / filename).read_bytes())
        modules = paths["promise-copy"] / "node_modules"
        (modules / "@opencode").mkdir(parents=True)
        (modules / "@opencode" / "plugin").symlink_to(plugin_root, target_is_directory=True)
        (modules / "effect").symlink_to(effect_root, target_is_directory=True)
        paths["promise-copy"] = paths["promise-copy"].resolve()
        self.assertEqual(file_hash(paths["promise"] / "server.js"), file_hash(paths["promise-copy"] / "server.js"))
        self.assertEqual((paths["promise"] / "server.js").read_bytes(), (paths["promise-copy"] / "server.js").read_bytes())
        for path in paths.values():
            source_name = "promise" if path.name == "promise-copy" else path.name
            for filename in ("package.json", "server.js"):
                expected_hash = PINNED_HASHES[source_name + "/" + filename]
                self.assertEqual(file_hash(path / filename), expected_hash, "loaded fixture copy SHA-256 mismatch")
                snapshots[path / filename] = expected_hash
        return paths, snapshots

    def isolated_environment(self, home, tmp):
        home.mkdir()
        tmp.mkdir()
        return {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "TMPDIR": str(tmp),
        }

    def start_chat_server(self):
        self.assertFalse(self.marker.exists(), "storage marker must be absent before launch")
        self.owns_marker = True
        ChatHandler.requests_seen = 0
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ChatHandler)
        self.server.daemon_threads = True
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        return "http://127.0.0.1:" + str(self.server.server_address[1])

    def begin_jsonl(self, process):
        self.jsonl_process = process
        self.jsonl_selector = selectors.DefaultSelector()
        self.jsonl_selector.register(process.stdout, selectors.EVENT_READ)

    def next_jsonl_message(self, deadline):
        while time.monotonic() < deadline:
            newline = self.jsonl_buffer.find(b"\n")
            if newline >= 0:
                line = bytes(self.jsonl_buffer[:newline])
                del self.jsonl_buffer[:newline + 1]
                if not line.strip():
                    continue
                try:
                    return json.loads(line)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self.fail("agent emitted a non-JSONL line")
            remaining = max(0, deadline - time.monotonic())
            if not self.jsonl_selector.select(remaining):
                break
            chunk = os.read(self.jsonl_process.stdout.fileno(), 4096)
            if not chunk:
                break
            self.jsonl_buffer.extend(chunk)
        self.fail("timed out waiting for a complete public JSONL line")

    def message(self, predicate, timeout, description):
        deadline = time.monotonic() + timeout
        for index, value in enumerate(self.jsonl_messages):
            if predicate(value):
                return self.jsonl_messages.pop(index)
        while time.monotonic() < deadline:
            value = self.next_jsonl_message(deadline)
            if predicate(value):
                return value
            self.jsonl_messages.append(value)
        self.fail("timed out waiting for " + description)

    def response(self, request_id, timeout=240):
        return self.message(lambda value: isinstance(value, dict) and value.get("id") == request_id,
                            timeout, "JSONL response ID " + str(request_id))

    def event_completed(self, session_id, item_id, timeout=240):
        return self.message(lambda value: self.completed_for(value, session_id, item_id), timeout,
                            "execution.completed for the requested session and item")

    def completed_for(self, value, session_id, item_id):
        return isinstance(value, dict) and value.get("event") == "execution.completed" \
            and value.get("sessionID") == session_id and value.get("itemID") == item_id and value.get("steps") == 1

    def marker_records(self):
        if not self.marker.exists():
            return []
        complete_lines = [line[:-1] for line in self.marker.read_bytes().splitlines(keepends=True) if line.endswith(b"\n")]
        try:
            return [json.loads(line.decode("utf-8")) for line in complete_lines]
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.fail("storage marker contains an invalid complete JSONL line")

    def wait_marker_records(self, count, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            records = self.marker_records()
            if len(records) == count:
                return records
            if len(records) > count:
                self.fail("more than one storage result line appeared for an activation")
            time.sleep(0.05)
        self.fail("storage result line was not written for the activation")

    def assert_storage_record(self, record, index):
        selection, _, plugin_id, shared_present, _ = SELECTIONS[index]
        self.assertEqual(record["id"], plugin_id)
        self.assertEqual(record["sharedBefore"], {"present": True, "value": SHARED} if shared_present else {"present": False})
        self.assertEqual(record["missingBefore"], {"present": False})
        self.assertEqual(record["afterObject"], {"present": True, "value": PROBE})
        self.assertEqual(record["afterNull"], {"present": True, "value": None})
        self.assertEqual(record["afterRemove"], {"present": False})
        for key in ("objectSetVoid", "nullSetVoid", "removeVoid", "sharedSetVoid"):
            self.assertIs(record[key], True, selection + " " + key + " must be void")

    def assert_storage_records(self, records):
        self.assertEqual(len(records), len(SELECTIONS))
        for index, record in enumerate(records):
            self.assert_storage_record(record, index)

    def wait_profiles_removed(self, profiles, deadline):
        while time.monotonic() < deadline and any(path.exists() for path in profiles):
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.assertFalse(any(path.exists() for path in profiles), "bridge profile roots remain after agent close")

    def test_promise_and_effect_storage_share_by_plugin_id_only(self):
        binary, bun, host, plugin_root, effect_root = self.runtime()
        workspace = self.root / "workspace"
        workspace.mkdir()
        home = self.root / "home"
        tmp = self.root / "tmp"
        env = self.isolated_environment(home, tmp)
        paths, snapshots = self.prepare_plugins(workspace, plugin_root, effect_root)
        self.assert_unchanged(snapshots)
        loopback_url = self.start_chat_server()
        session_tag = uuid.uuid4().hex
        db_file = self.root / ("m5-storage-" + session_tag + ".sqlite")
        process = subprocess.Popen([binary, "agent", "--db", str(db_file), "--directory", str(workspace),
                                    "--base-url", loopback_url, "--model", "fixture-unused",
                                    "--bun", bun, "--host", host],
                                   cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
        self.processes.append(process)
        self.begin_jsonl(process)
        try:
            self.assertEqual(self.message(lambda value: isinstance(value, dict) and value.get("event") == "ready",
                                          70, "agent ready event"), {"event": "ready", "protocol": "m2a/2"})
            request_id = 1
            for index, (selection, plugin_mode, plugin_id, _, target_key) in enumerate(SELECTIONS, 1):
                session_id = "s" + str(index)
                item_id = "i" + str(index)
                create = {"id": request_id, "op": "session.create", "sessionID": session_id,
                          "plugins": {"mode": plugin_mode, "paths": [str(paths[target_key])]}}
                process.stdin.write((json.dumps(create, ensure_ascii=False) + "\n").encode("utf-8"))
                process.stdin.flush()
                self.assertEqual(self.response(request_id), {"id": request_id, "ok": True, "result": {"sessionID": session_id}})
                request_id += 1
                prompt = {"id": request_id, "op": "session.prompt", "sessionID": session_id,
                          "itemID": item_id, "text": "storage"}
                process.stdin.write((json.dumps(prompt) + "\n").encode("utf-8"))
                process.stdin.flush()
                self.assertEqual(self.response(request_id), {"id": request_id, "ok": True,
                                                              "result": {"sessionID": session_id, "itemID": item_id}})
                request_id += 1
                self.event_completed(session_id, item_id)
                records = self.wait_marker_records(index)
                self.assert_storage_record(records[-1], index - 1)
                self.assert_unchanged(snapshots)
            records = self.marker_records()
            self.assert_storage_records(records)
            self.assertGreaterEqual(ChatHandler.requests_seen, 4, "local model fixture did not receive prompts")
            self.assert_unchanged(snapshots)
            profiles = sorted(path for path in tmp.glob("opencode-rust-bridge-*") if path.is_dir() and not path.is_symlink())
            self.assertTrue(profiles, "no ordinary bridge profile was observed before close")
            close_deadline = time.monotonic() + 10
            process.stdin.write((json.dumps({"id": "close", "op": "close"}) + "\n").encode("utf-8"))
            process.stdin.flush()
            self.assertEqual(self.response("close", max(0, close_deadline - time.monotonic())),
                             {"id": "close", "ok": True, "result": None})
            self.assertEqual(process.wait(timeout=max(0, close_deadline - time.monotonic())), 0)
            self.wait_profiles_removed(profiles, close_deadline)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()
            if self.jsonl_selector:
                self.jsonl_selector.close()
            self.assert_unchanged(snapshots)


if __name__ == "__main__":
    unittest.main()
