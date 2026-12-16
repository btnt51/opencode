"""Public checks that database open denial preserves Plugin storage RPCs."""

import hashlib
import http.server
import json
import os
import shutil
import signal
import stat
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from test_plugin_storage_scan import AgentJsonl, ModelState, model_handler


DATABASE = Path("/sandbox/markers/m5-storage-denial-session.sqlite")
MARKER = Path("/sandbox/markers/storage-denial.jsonl")
FIXTURE_HASHES = {
    "promise_denial.ts": "b80aaa2acd572fce28a799cc2a9d616d93316dec64c255424b863e9812cb1a5a",
    "effect_denial.ts": "c68781f2d2b743ffd1b008ecc0c6b719fe2c0f4c8fd16d496e9a4b0e27376521",
}
VALUE_PROMISE = {"owner": "promise", "items": [1, True, None]}
OTHER_PROMISE = {"after": "promise"}
VALUE_EFFECT = {"owner": "effect", "items": [1, True, None]}
OTHER_EFFECT = {"after": "effect"}


class StorageDenialTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-storage-denial-")
        self.root = Path(self.temp.name).resolve()
        self.marker_sources = {
            name: Path(__file__).resolve().parent / name for name in FIXTURE_HASHES
        }
        self.fixture_bytes = {name: path.read_bytes() for name, path in self.marker_sources.items()}
        for name, data in self.fixture_bytes.items():
            self.assertEqual(hashlib.sha256(data).hexdigest(), FIXTURE_HASHES[name], "pinned fixture changed")
        self.assertTrue(MARKER.parent.is_dir(), "coordinator marker directory is unavailable")
        self.assertFalse(MARKER.exists(), "storage denial marker must be absent before Agent start")
        self.assertTrue(DATABASE.parent.is_dir(), "fixed database directory is unavailable")
        self.model_state = ModelState()
        self.provider = http.server.ThreadingHTTPServer(("127.0.0.1", 0), model_handler(self.model_state))
        self.provider.daemon_threads = True
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.process = None
        self.jsonl = None
        self.fixture_copies = []

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=2)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=3)
        if self.jsonl is not None:
            self.jsonl.thread.join(timeout=2)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None:
                    stream.close()
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=3)
        if MARKER.exists():
            MARKER.unlink()
        self.temp.cleanup()

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(
                self.json_types_equal(expected[key], actual[key]) for key in expected
            )
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(
                self.json_types_equal(left, right) for left, right in zip(expected, actual)
            )
        return expected == actual

    def present(self, value):
        return {"present": False} if value is None else {"present": True, "value": value}

    def marker_rows(self, expected_count):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if MARKER.is_file():
                try:
                    rows = [json.loads(line) for line in MARKER.read_text(encoding="utf-8").splitlines()]
                except (UnicodeDecodeError, json.JSONDecodeError):
                    time.sleep(0.05)
                    continue
                if len(rows) >= expected_count:
                    self.assertEqual(len(rows), expected_count, "unexpected storage denial marker row count")
                    return rows
            time.sleep(0.05)
        self.fail("storage denial marker rows did not appear")

    def assert_attempt(self, row, plugin, mode):
        self.assertEqual(set(row), {"plugin", "mode", "opened", "error"})
        self.assertEqual(row["plugin"], plugin)
        self.assertEqual(row["mode"], mode)
        self.assertIs(row["opened"], False)
        self.assertEqual(set(row["error"]), {"code"})
        allowed = {"EACCES", "EPERM"} if mode == "r" else {"EACCES", "EPERM", "EROFS"}
        self.assertIn(row["error"]["code"], allowed)

    def assert_storage_report(self, row, plugin, initial, value, other):
        self.assertEqual(set(row), {"plugin", "storage", "neighbor"})
        self.assertEqual(row["plugin"], plugin)
        self.assertEqual(set(row["storage"]), {"initial", "initialGuard", "afterAttempts", "final"})
        if initial is not None:
            self.assertTrue(self.json_types_equal(row["storage"]["initial"], initial))
        self.assertTrue(self.json_types_equal(row["storage"]["initialGuard"], self.present(value)))
        self.assertTrue(self.json_types_equal(row["storage"]["afterAttempts"], self.present(value)))
        self.assertTrue(self.json_types_equal(row["storage"]["final"], {
            "after": self.present(other),
            "guard": self.present(value),
        }))
        self.assertTrue(self.json_types_equal(row["neighbor"], {"created": True, "opened": ["r", "r+"]}))

    def assert_fixture_bytes(self):
        for name, source, copy, original in self.fixture_copies:
            self.assertEqual(hashlib.sha256(original).hexdigest(), FIXTURE_HASHES[name])
            self.assertEqual(source.read_bytes(), original, "plugin source changed during activations: " + name)
            self.assertEqual(copy.read_bytes(), original, "plugin copy changed during activations: " + name)

    def prepare_plugin(self, name):
        plugin_root = os.environ.get("OPENCODE_TEST_PLUGIN_ROOT")
        effect_root = os.environ.get("OPENCODE_TEST_EFFECT_ROOT")
        for key, value in (("OPENCODE_TEST_PLUGIN_ROOT", plugin_root), ("OPENCODE_TEST_EFFECT_ROOT", effect_root)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + key + " is required")
        plugin_dir = self.root / "plugins" / name
        plugin_dir.mkdir(parents=True)
        source = self.marker_sources[name]
        copy = plugin_dir / name
        shutil.copyfile(source, copy)
        node_modules = plugin_dir / "node_modules"
        namespace = node_modules / "@opencode"
        namespace.mkdir(parents=True)
        (namespace / "plugin").symlink_to(plugin_root, target_is_directory=True)
        (node_modules / "effect").symlink_to(effect_root, target_is_directory=True)
        self.assertEqual(copy.read_bytes(), self.fixture_bytes[name], "temporary plugin copy changed")
        self.fixture_copies.append((name, source, copy, self.fixture_bytes[name]))
        return copy

    def start_agent(self):
        home, xdg_config, xdg_data, xdg_cache, xdg_state, tmp, workspace = [
            self.root / name for name in
            ("home", "xdg-config", "xdg-data", "xdg-cache", "xdg-state", "tmp", "workspace")
        ]
        for path in (home, xdg_config, xdg_data, xdg_cache, xdg_state, tmp, workspace):
            path.mkdir(parents=True, exist_ok=True)
        binary = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        host = os.environ.get("OPENCODE_BRIDGE_HOST")
        for key, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun), ("OPENCODE_BRIDGE_HOST", host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + key + " is required")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "XDG_STATE_HOME": str(xdg_state),
            "TMPDIR": str(tmp),
        }
        base_url = "http://127.0.0.1:" + str(self.provider.server_address[1])
        self.process = subprocess.Popen(
            [binary, "agent", "--db", str(DATABASE), "--directory", str(workspace), "--base-url", base_url,
             "--model", "fixture-unused", "--bun", bun, "--host", host],
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.jsonl = AgentJsonl(self.process)
        ready = self.jsonl.wait_ready()
        self.assertTrue(self.json_types_equal(ready, {"event": "ready", "protocol": "m2a/2"}), "ready event mismatch")
        self.assertFalse(DATABASE.is_symlink(), "fixed database path must be an ordinary file")
        self.assertTrue(DATABASE.is_file(), "fixed database file was not created before ready")
        self.assertTrue(stat.S_ISREG(DATABASE.stat().st_mode), "fixed database is not a regular file")
        return {"workspace": workspace, "tmp": tmp}

    def activate(self, phase, session_id, item_id, mode, plugin_path):
        create_id = phase * 2 + 1
        prompt_id = create_id + 1
        created = self.jsonl.send({
            "id": create_id,
            "op": "session.create",
            "sessionID": session_id,
            "plugins": {"mode": mode, "paths": [str(plugin_path)]},
        }, create_id)
        self.assertTrue(self.json_types_equal(created.get("result"), {"sessionID": session_id}),
                        "session.create result mismatch")
        prompted = self.jsonl.send({
            "id": prompt_id,
            "op": "session.prompt",
            "sessionID": session_id,
            "itemID": item_id,
            "text": "storage denial " + mode,
        }, prompt_id)
        self.assertTrue(self.json_types_equal(prompted.get("result"), {
            "sessionID": session_id, "itemID": item_id,
        }), "session.prompt result mismatch")
        event = self.jsonl.wait_execution(session_id, item_id)
        self.assertEqual(event.get("sessionID"), session_id)
        self.assertEqual(event.get("itemID"), item_id)
        self.assertEqual(event.get("steps"), 1)

    def descendants(self, root_pid):
        parents = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
                parents[int(entry.name)] = int(fields[1])
            except (OSError, ValueError, IndexError):
                continue
        found = set()
        frontier = {root_pid}
        while frontier:
            children = {pid for pid, parent in parents.items() if parent in frontier and pid not in found}
            found.update(children)
            frontier = children
        return found

    def bridge_profiles(self, tmp):
        found = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                found.append(path)
        return found

    def assert_children_gone(self, pids, deadline):
        while time.monotonic() < deadline:
            active = set()
            for pid in pids:
                try:
                    state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
                    if state != "Z":
                        active.add(pid)
                except FileNotFoundError:
                    pass
            if not active:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("Agent child processes remained after close")

    def close_agent(self, tmp):
        self.assertIsNone(self.process.poll(), "Agent exited before close")
        child_pids = self.descendants(self.process.pid)
        profiles = self.bridge_profiles(tmp)
        self.assertTrue(profiles, "no bridge profile was observed before close")
        started = time.monotonic()
        bridge_deadline = started + 5
        agent_deadline = started + 10
        close_id = 90
        self.process.stdin.write(json.dumps({"id": close_id, "op": "close"}).encode("utf-8") + b"\n")
        self.process.stdin.flush()
        response = self.jsonl.wait_response(close_id, timeout=max(0.1, agent_deadline - time.monotonic()))
        self.assertTrue(self.json_types_equal(response, {"id": close_id, "ok": True, "result": None}),
                        "Agent close response mismatch")
        self.assertLessEqual(time.monotonic(), bridge_deadline, "bridge close deadline elapsed during response")
        self.assertLessEqual(time.monotonic(), agent_deadline, "close response arrived after deadline")
        while time.monotonic() < bridge_deadline:
            current = self.bridge_profiles(tmp)
            if not current and all(not profile.exists() for profile in profiles):
                break
            time.sleep(min(0.05, max(0, bridge_deadline - time.monotonic())))
        self.assertTrue(not self.bridge_profiles(tmp) and all(not profile.exists() for profile in profiles),
                        "bridge profile remained after close")
        self.assertEqual(self.process.wait(timeout=max(0, agent_deadline - time.monotonic())), 0)
        self.assert_children_gone(child_pids, agent_deadline)
        self.process.stdin.close()
        self.jsonl.thread.join(timeout=2)
        self.assertFalse(self.jsonl.thread.is_alive(), "Agent stdout reader did not stop after close")
        self.process.stdout.close()

    def test_denied_database_open_keeps_public_storage_available(self):
        server = self.start_agent()
        promise_plugin = self.prepare_plugin("promise_denial.ts")
        effect_plugin = self.prepare_plugin("effect_denial.ts")
        self.activate(0, "storage-denial-promise", "storage-denial-item-promise", "promise", promise_plugin)
        rows = self.marker_rows(3)
        self.assert_attempt(rows[0], "promise", "r")
        self.assert_attempt(rows[1], "promise", "r+")
        self.assert_storage_report(rows[2], "promise", None, VALUE_PROMISE, OTHER_PROMISE)
        self.assert_fixture_bytes()

        self.activate(1, "storage-denial-effect", "storage-denial-item-effect", "effect", effect_plugin)
        rows = self.marker_rows(6)
        self.assert_attempt(rows[3], "effect", "r")
        self.assert_attempt(rows[4], "effect", "r+")
        self.assert_storage_report(rows[5], "effect", {
            "guard": self.present(VALUE_PROMISE), "after": self.present(OTHER_PROMISE),
        }, VALUE_EFFECT, OTHER_EFFECT)
        self.close_agent(server["tmp"])
        self.assert_fixture_bytes()
        with self.model_state.lock:
            self.assertEqual(self.model_state.count, 2)
            self.assertEqual(self.model_state.paths, ["/chat/completions", "/chat/completions"])


if __name__ == "__main__":
    unittest.main()
